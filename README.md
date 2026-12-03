# RAGShield 🛡️
### AI-Powered RAG Security Testing Framework

> 🚧 **Work in Progress** — RAGShield is an actively developed project exploring security testing and prompt injection defense in Retrieval-Augmented Generation (RAG) applications.

RAGShield aims to improve the security of document-based AI applications by identifying prompt injection attempts in retrieved content and evaluating defensive strategies.

## 🎯 Project Overview

RAGShield combines document processing, semantic retrieval, and security screening to investigate potential prompt injection risks in RAG pipelines.

## ✨ Implemented Features

- **Document Ingestion:** PDF document upload, text extraction, and chunking.
- **Vector Embeddings:** Generates semantic embeddings using Sentence Transformers.
- **Semantic Retrieval:** Uses FAISS for similarity-based document retrieval.
- **Prompt Injection Detection:** Screens retrieved context for direct and indirect prompt injection patterns.
- **Context Preservation:** Aims to retain benign document content while handling suspicious instructions.
- **STRIP Defense:** Implements a defense mode for handling potentially malicious retrieved instructions.
- **Backend API:** Built using FastAPI.

## 🛠️ Tech Stack

| Category | Technologies |
|---|---|
| Backend | Python, FastAPI |
| Frontend | React.js |
| Vector Search | FAISS |
| Embeddings | Sentence Transformers |
| Database | PostgreSQL / SQLite fallback |
| AI Integration | Gemini API (integration in progress) |

## 🏗️ Architecture

1. Upload and extract text from documents.
2. Split extracted text into manageable chunks.
3. Generate embeddings for semantic representation.
4. Store and retrieve relevant chunks using FAISS.
5. Screen retrieved context for potential prompt injection.
6. Apply defensive processing and evaluate results.

## 🚀 Running Locally

### Backend

```bash
cd backend

python -m venv .venv
```

Activate the virtual environment on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the FastAPI server:

```bash
uvicorn app.main:app --reload
```

### Frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

## 🔬 Current Development

The project is under active development. Current focus areas include:

- Improving prompt injection detection.
- Expanding security evaluation and testing.
- Integrating and validating LLM-based evaluation.
- Connecting frontend workflows with backend APIs.
- Improving defense effectiveness and reliability.

## 🎯 Project Goal

To explore practical security mechanisms for RAG-based applications and develop a framework for evaluating prompt injection risks in document-grounded AI systems.

---

**Status:** Work in Progress  
**Developer:** Vanshika Verma
