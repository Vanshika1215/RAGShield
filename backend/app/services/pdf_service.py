import io
import logging
from pathlib import Path
from typing import List, Dict, Any, Tuple
import fitz  # PyMuPDF

logger = logging.getLogger(__name__)

# Check if pytesseract OCR engine is available on the host
OCR_AVAILABLE = False
try:
    import pytesseract
    from PIL import Image
    # Check if tesseract binary can be executed
    pytesseract.get_tesseract_version()
    OCR_AVAILABLE = True
    logger.info("Tesseract OCR engine is available on the system.")
except Exception:
    logger.info("Tesseract OCR binary not found on PATH. Scanned PDFs will fall back gracefully.")

class PDFExtractionService:
    """
    Extracts text from PDF documents using PyMuPDF as the primary engine,
    with an automated character-density check and OCR fallback for scanned pages.
    """

    def __init__(self, min_char_threshold: int = 50):
        self.min_char_threshold = min_char_threshold

    def extract_text(self, pdf_path: Path) -> Tuple[List[Dict[str, Any]], bool]:
        """
        Extracts text page by page.
        Returns:
            Tuple of:
            - List of page dicts: [{"page_number": int, "text": str, "is_ocr": bool, "char_count": int}]
            - Boolean flag indicating whether scanned/low-density pages were detected
        """
        extracted_pages = []
        has_scanned_pages = False

        doc = fitz.open(str(pdf_path))
        try:
            for page_index in range(len(doc)):
                page = doc[page_index]
                page_num = page_index + 1
                
                # Primary extraction: native vector text
                text = page.get_text("text").strip()
                char_count = len(text)
                is_ocr = False

                # Density Check: if text is below threshold, attempt OCR fallback
                if char_count < self.min_char_threshold:
                    has_scanned_pages = True
                    logger.warning(
                        f"Page {page_num} in '{pdf_path.name}' has low text density ({char_count} chars). "
                        f"Attempting OCR fallback."
                    )
                    
                    ocr_text = self._attempt_ocr(page)
                    if ocr_text:
                        text = ocr_text
                        char_count = len(text)
                        is_ocr = True
                        logger.info(f"Page {page_num}: OCR extraction recovered {char_count} characters.")
                    else:
                        logger.warning(f"Page {page_num}: OCR unavailable or yielded no text.")

                extracted_pages.append({
                    "page_number": page_num,
                    "text": text,
                    "is_ocr": is_ocr,
                    "char_count": char_count
                })
        finally:
            doc.close()

        return extracted_pages, has_scanned_pages

    def _attempt_ocr(self, page: fitz.Page) -> str:
        """Attempts OCR via PyMuPDF native OCR or pytesseract."""
        # 1. Try PyMuPDF native OCR (if Tesseract data is installed)
        try:
            textpage_ocr = page.get_textpage_ocr(dpi=150, full=True)
            text = textpage_ocr.extractText().strip()
            if text:
                return text
        except Exception:
            pass

        # 2. Try pytesseract via Pillow pixmap if installed on host
        if OCR_AVAILABLE:
            try:
                pix = page.get_pixmap(dpi=150)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                text = pytesseract.image_to_string(img).strip()
                return text
            except Exception as e:
                logger.error(f"Pytesseract fallback failed: {e}")

        return ""

pdf_service = PDFExtractionService()
