# Company Knowledge Agent

An AI-powered, multi-tenant company knowledge platform built with **FastAPI, RAG, Google Gemini, PostgreSQL, pgvector, MCP, and LangGraph**.

Company Knowledge Agent enables organizations to manage internal documents, retrieve relevant information through semantic search, generate AI-powered answers with source citations, and execute controlled document operations through an AI agent with human approval workflows.

## Key Features

- **Multi-Tenant Architecture:** Organization-level data isolation.
- **Authentication & Authorization:** JWT authentication, password hashing, and role-based access control (RBAC).
- **Document Management:** Upload and manage PDF and DOCX documents.
- **RAG Pipeline:** Document extraction, text chunking, embeddings, vector storage, semantic retrieval, and answer generation.
- **Citation-Based Answers:** AI responses include references to retrieved document sources.
- **MCP Integration:** Exposes company document operations as tools for AI agents.
- **LangGraph Agent:** Routes user requests between knowledge retrieval and action workflows.
- **Human-in-the-Loop (HITL):** Sensitive operations, such as document deletion, require approval before execution.
- **Retrieval Evaluation:** Includes Precision@K, Recall@K, and Mean Reciprocal Rank (MRR).
- **Docker Support:** Containerized API and PostgreSQL deployment.

## Architecture

```mermaid
flowchart TD
    U[Client] --> API[FastAPI]
    API --> AUTH[JWT Authentication]
    AUTH --> RBAC[RBAC & Tenant Isolation]
    RBAC --> AGENT[LangGraph Agent]

    AGENT --> INTENT[Intent Classification]
    INTENT -->|Knowledge Query| RAG[RAG Pipeline]
    INTENT -->|Action Request| MCP[MCP Tools]

    RAG --> RET[Semantic Retrieval]
    RET --> PG[(PostgreSQL + pgvector)]
    RET --> LLM[Google Gemini]
    LLM --> CIT[Answer with Citations]

    MCP --> OPS[Document Operations]
    OPS --> HITL[Human Approval]
    HITL --> DB[(PostgreSQL)]
    HITL --> STORAGE[Document Storage]
```

## RAG Pipeline

The document intelligence workflow follows these stages:

1. **Ingestion:** Upload PDF or DOCX documents.
2. **Extraction:** Extract and clean document text.
3. **Chunking:** Split text into manageable chunks with overlap.
4. **Embedding Generation:** Generate vector embeddings using Google Gemini.
5. **Vector Storage:** Store document chunks and embeddings in PostgreSQL using pgvector.
6. **Retrieval:** Find relevant chunks using semantic similarity search.
7. **Generation:** Use retrieved context to generate answers with Gemini.
8. **Citations:** Return source references alongside generated answers.
9. **Evaluation:** Measure retrieval quality using Precision@K, Recall@K, and MRR.

## Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python, FastAPI |
| AI / LLM | Google Gemini |
| RAG | Embeddings, Chunking, Semantic Search |
| Vector Database | PostgreSQL, pgvector |
| ORM & Migrations | SQLAlchemy, Alembic |
| Authentication | JWT, Argon2, RBAC |
| AI Agent | LangGraph |
| Tool Integration | Model Context Protocol (MCP) |
| Human Approval | LangGraph Interrupts & Checkpointing |
| Document Processing | PyPDF, python-docx |
| Containerization | Docker, Docker Compose |
| Package Management | uv |

## Project Structure

```text
company-knowledge-agent/
│
├── app/
│   ├── agents/          # LangGraph agent and workflow nodes
│   ├── api/             # FastAPI routes
│   ├── core/            # Configuration, security and permissions
│   ├── db/              # Database connection and sessions
│   ├── mcp/             # MCP server and document tools
│   ├── models/          # SQLAlchemy models
│   ├── rag/             # Chunking, embeddings, retrieval and evaluation
│   ├── schemas/         # Pydantic schemas
│   └── services/        # Business logic and document processing
│
├── migrations/          # Alembic database migrations
├── scripts/             # Utility scripts
├── storage/             # Uploaded document storage (runtime)
├── Dockerfile
├── docker-compose.yml
├── main.py
├── pyproject.toml
├── uv.lock
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- Docker Desktop with Docker Compose
- Google Gemini API key

### 1. Clone the Repository

```powershell
git clone https://github.com/Umair13t/company-knowledge-agent.git

cd company-knowledge-agent
```

### 2. Configure Environment Variables

Create a `.env` file in the project root:

```env
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_secure_password
POSTGRES_DB=company_knowledge_agent

DATABASE_URL=postgresql+psycopg://postgres:your_secure_password@localhost:5432/company_knowledge_agent

JWT_SECRET_KEY=replace_with_a_strong_random_secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

GEMINI_API_KEY=your_gemini_api_key

EMBEDDING_MODEL=gemini-embedding-2
EMBEDDING_DIMENSIONS=768
GENERATION_MODEL=gemini-3.8-flash
```

Never commit your `.env` file or expose API keys and database credentials.

### 3. Run with Docker Compose

The recommended setup runs the API and PostgreSQL with pgvector using Docker Compose.

```powershell
docker compose up --build
```

The API will be available at:

```text
http://localhost:8000
```

Interactive API documentation:

```text
http://localhost:8000/docs
```

Docker Compose starts PostgreSQL, waits for its health check, applies database migrations, and then starts the FastAPI application.

### 4. Run Locally (Optional)

Install dependencies:

```powershell
uv sync
```

Make sure PostgreSQL with the pgvector extension is running and your `.env` contains the correct local `DATABASE_URL`.

Apply migrations:

```powershell
uv run --project . alembic upgrade head
```

Start the API:

```powershell
uv run --project . uvicorn main:app --reload
```

## API Overview

| Endpoint | Method | Description |
|---|---|---|
| `/auth/register` | POST | Register an organization and user |
| `/auth/login` | POST | Authenticate and obtain an access token |
| `/auth/me` | GET | Get the authenticated user |
| `/documents/` | POST | Upload a document |
| `/chat/search` | POST | Search relevant document chunks |
| `/chat/ask` | POST | Ask questions using RAG |
| `/agent/chat` | POST | Interact with the LangGraph agent |
| `/agent/approve` | POST | Approve or reject a pending action |
| `/evaluation/retrieval` | GET | Evaluate retrieval performance |

Use the interactive Swagger documentation at `/docs` for request schemas and endpoint details.

## MCP Tools

The MCP server exposes document operations to the AI agent, including:

- `search_company_documents`
- `get_document_details`
- `list_company_documents`
- `get_document_chunks`
- `delete_company_document`

MCP operations derive the authenticated user's identity and organization context from the access token. This prevents the AI model from choosing arbitrary tenant identifiers.

## Human-in-the-Loop Workflow

Sensitive actions are not executed immediately.

For example, when a user requests document deletion:

1. The agent identifies the requested action.
2. LangGraph pauses execution and creates a pending approval state.
3. The API returns an approval request and thread ID.
4. An authorized user approves or rejects the request.
5. The workflow resumes using its persisted checkpoint.
6. The operation is executed only after approval and authorization checks.

## Security Considerations

- JWT-based authentication.
- Argon2 password hashing.
- Role-based permissions.
- Organization-level tenant isolation.
- Server-side authorization for MCP operations.
- Environment-based secrets and configuration.
- Human approval for sensitive operations.

## Current Project Status

The project has been implemented with the core authentication, document processing, RAG, MCP, LangGraph agent, and human-approval workflows.

Docker deployment, database migrations, document retrieval, citation-based answers, and the approval-based deletion workflow have been tested.

Retrieval evaluation and additional production hardening remain areas for further validation and improvement.

## Future Improvements

- Automated integration and end-to-end testing.
- Improved retrieval evaluation with a larger ground-truth dataset.
- Hybrid search and reranking.
- Background document ingestion and processing.
- Observability, structured logging, and tracing.
- Production deployment and CI/CD automation.

## Author

**Umair**

GitHub: [@Umair13t](https://github.com/Umair13t)

Project Repository: [Company Knowledge Agent](https://github.com/Umair13t/company-knowledge-agent)

---

*Built to explore practical AI backend engineering, RAG systems, secure multi-tenant architectures, MCP integrations, and agentic workflows.*
