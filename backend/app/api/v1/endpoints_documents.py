import uuid
import shutil
import logging
from pathlib import Path
from typing import List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from ...core.config import settings
from ...core.database import get_db
from ...core.faiss_id_allocator import allocate_next_faiss_ids
from ...models import Document, DocumentChunk
from ...schemas import DocumentResponse, DocumentChunkResponse, DocumentListResponse
from ...services.pdf_service import pdf_service
from ...services.chunking_service import chunking_service
from ...services.embedding_service import embedding_service
from ...services.vector_store import vector_store

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/documents", tags=["Documents"])

@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Uploads a PDF, extracts text (PyMuPDF with OCR fallback),
    generates chunks, embeds with Sentence Transformers, and indexes in FAISS.
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF documents are supported."
        )

    # 1. Save uploaded file securely
    unique_filename = f"{uuid.uuid4().hex}_{file.filename}"
    file_path = settings.UPLOAD_DIR / unique_filename

    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        logger.error(f"Failed to write uploaded file: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to save file.")

    file_size = file_path.stat().st_size

    # 2. Extract text with PyMuPDF + density check
    try:
        pages, has_scanned_pages = pdf_service.extract_text(file_path)
    except Exception as e:
        logger.error(f"PDF extraction error: {e}")
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"PDF extraction error: {e}")

    # 3. Create Chunks
    chunks_data = chunking_service.chunk_document_pages(pages)
    if not chunks_data:
        logger.warning(f"No readable text chunks extracted from '{file.filename}'.")

    # 4. Allocate unique, positive FAISS IDs via centralized allocator
    next_faiss_ids = allocate_next_faiss_ids(db, len(chunks_data))

    # 5. Generate Embeddings
    chunk_contents = [c["content"] for c in chunks_data]
    if chunk_contents:
        embeddings = embedding_service.encode(chunk_contents)
        # Add to FAISS IndexIDMap2
        vector_store.add_vectors(embeddings, next_faiss_ids)

    # 6. Save Document and Chunks in DB
    doc_status = "PARTIAL_TEXT_NO_OCR" if has_scanned_pages and not any(p["is_ocr"] for p in pages) else "INDEXED"

    document = Document(
        filename=unique_filename,
        original_name=file.filename,
        file_size_bytes=file_size,
        page_count=len(pages),
        has_scanned_pages=has_scanned_pages,
        status=doc_status
    )
    db.add(document)
    db.flush()  # populate document.id

    db_chunks = []
    for c_data, faiss_id in zip(chunks_data, next_faiss_ids):
        db_chunk = DocumentChunk(
            document_id=document.id,
            chunk_index=c_data["chunk_index"],
            content=c_data["content"],
            token_count=c_data["token_count"],
            faiss_id=faiss_id,
            is_poisoned=False
        )
        db_chunks.append(db_chunk)

    db.add_all(db_chunks)
    db.commit()
    db.refresh(document)

    response_data = DocumentResponse.model_validate(document)
    response_data.chunk_count = len(db_chunks)
    return response_data

@router.get("", response_model=DocumentListResponse)
def list_documents(db: Session = Depends(get_db)):
    """Lists all uploaded documents with chunk counts."""
    docs = db.query(Document).order_by(Document.created_at.desc()).all()
    results = []
    for doc in docs:
        item = DocumentResponse.model_validate(doc)
        item.chunk_count = len(doc.chunks)
        results.append(item)
    return DocumentListResponse(documents=results, total=len(results))

@router.get("/{doc_id}/chunks", response_model=List[DocumentChunkResponse])
def get_document_chunks(doc_id: str, db: Session = Depends(get_db)):
    """Retrieves all text chunks and metadata for a given document."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    
    chunks = db.query(DocumentChunk).filter(DocumentChunk.document_id == doc_id).order_by(DocumentChunk.chunk_index).all()
    return [DocumentChunkResponse.model_validate(c) for c in chunks]

@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: str, db: Session = Depends(get_db)):
    """
    Deletes a document, cascades deletion of chunks,
    and synchronizes FAISS index by removing all associated vectors.
    """
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    # 1. Gather all faiss_ids for this document
    faiss_ids = [chunk.faiss_id for chunk in doc.chunks]

    # 2. Remove vectors from FAISS
    if faiss_ids:
        vector_store.remove_ids(faiss_ids)

    # 3. Delete file from storage
    file_path = settings.UPLOAD_DIR / doc.filename
    if file_path.exists():
        try:
            file_path.unlink()
        except OSError as e:
            logger.warning(f"Could not delete physical file: {e}")

    # 4. Cascading DB deletion
    db.delete(doc)
    db.commit()
    logger.info(f"Deleted document {doc_id} and removed {len(faiss_ids)} vectors from FAISS.")
    return None
