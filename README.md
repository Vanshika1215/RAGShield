# RAGShield 🛡️

**AI-Powered RAG Security Testing Framework**

RAGShield is an ongoing project focused on exploring security risks in Retrieval-Augmented Generation (RAG) applications. It combines document processing, semantic retrieval, and security-oriented components to help evaluate how document-based AI systems handle potentially malicious or poisoned content.

<sub>🚧 Work in Progress — Features and implementation are actively evolving.</sub>

## Overview

Retrieval-Augmented Generation (RAG) applications retrieve relevant information from external documents before generating responses. However, malicious instructions or poisoned content within those documents can introduce security risks.

RAGShield is being developed to explore these risks and support security testing of document-based RAG workflows.

## Tech Stack

| Layer | Technologies |
|---|---|
| Backend | Python, FastAPI |
| Frontend | React 19, Vite |
| Styling | Tailwind CSS |
| API Communication | Axios |
| Embeddings | Sentence Transformers |
| Vector Search | FAISS |
| Database | PostgreSQL, SQLAlchemy |
| LLM Integration | Google Gemini API |
| Document Processing | PyMuPDF, Tesseract OCR |
| Visualization | Recharts |
| Testing | Pytest |

## Current Project Structure

```text
RAGShield/
├── backend/
│   ├── app/
│   │   ├── services/
│   │   │   ├── chunking_service.py
│   │   │   ├── embedding_service.py
│   │   │   ├── pdf_service.py
│   │   │   ├── rag_service.py
│   │   │   └── vector_store.py
│   │   └── security_engine/
│   ├── tests/
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
│
├── .env.example
├── .gitignore
└── README.md
```

## Core Components

- **Document Processing:** PDF text extraction and document preparation.
- **Text Chunking:** Splitting extracted content into manageable chunks for retrieval.
- **Embedding Generation:** Generating vector representations using Sentence Transformers.
- **Vector Search:** FAISS-based vector storage and similarity retrieval.
- **RAG Workflow:** Backend services for document retrieval and RAG processing.
- **Security Engine:** Security-oriented components for investigating poisoned documents and potentially unsafe retrieved context.
- **Testing:** Automated tests for context screening and FAISS ID allocation.

## Configuration

The project uses environment variables for application configuration.

1. Create a `.env` file in the project root.
2. Copy the contents of `.env.example` into it.
3. Configure your database connection and Gemini API key.

Important configuration variables include:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Database connection |
| `GEMINI_API_KEY` | Google Gemini API authentication |
| `GEMINI_MODEL` | Gemini model selection |
| `EMBEDDING_MODEL_NAME` | Sentence Transformer model |
| `FAISS_INDEX_PATH` | FAISS index persistence path |
| `UPLOAD_DIR` | Document upload directory |
| `DEFAULT_TOP_K` | Number of retrieval results |
| `SIMILARITY_THRESHOLD` | Retrieval similarity threshold |
| `ENABLE_LLM_JUDGE` | Optional LLM evaluation setting |

Default embedding configuration uses `all-MiniLM-L6-v2` with 384-dimensional embeddings.

**Never commit your actual `.env` file or API credentials.**

## Local Setup

### Prerequisites

- Python 3.11 or 3.12
- Node.js and npm
- PostgreSQL (if using PostgreSQL configuration)
- Google Gemini API key for Gemini-powered functionality

### 1. Clone the repository

```bash
git clone https://github.com/Vanshika1215/RAGShield.git
cd RAGShield
```

### 2. Configure the backend

```bash
cd backend

python -m venv .venv
```

Activate the environment:

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure the root `.env` file using `.env.example` before starting the backend.

### 3. Start the backend

From the `backend` directory:

```bash
uvicorn app.main:app --reload
```

If the application entry point or import path changes, adjust the command accordingly.

FastAPI documentation, when the backend is running:

```text
http://127.0.0.1:8000/docs
```

### 4. Configure the frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Vite will display the local development URL in the terminal.

## Testing

Backend tests are written using Pytest.

From the `backend` directory:

```bash
pytest
```

## Development Status

RAGShield is under active development.

Current development areas include:

- Document ingestion and processing
- Embedding generation and vector retrieval
- RAG workflow development
- Security-oriented context screening
- Testing and evaluation of security components
- Frontend and backend integration

Some integrations and workflows may require additional configuration or further implementation.

## Future Improvements

- Expand prompt injection and poisoned-document test coverage.
- Improve security evaluation and mitigation analysis.
- Extend the evaluation dashboard.
- Improve error handling and observability.
- Strengthen automated testing and documentation.

## Author

**Vanshika Verma**

B.Tech Computer Science and Engineering

GitHub: [@Vanshika1215](https://github.com/Vanshika1215)

---

*RAGShield is an independent development project focused on RAG security experimentation and learning.*
