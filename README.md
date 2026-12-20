# 🧠 Company Knowledge Agent

**An enterprise-grade, multi-tenant AI knowledge platform: secure document intelligence, citation-backed answers, and human-approved AI actions.**

![Python](https://img.shields.io/badge/Python-3.13+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-Async%20Workers-37814A?logo=celery&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Agents-1C3C3C)
![Gemini](https://img.shields.io/badge/Google-Gemini-4285F4?logo=google&logoColor=white)

Company Knowledge Agent lets organizations upload internal documents, search them semantically, and get **AI-generated answers with source citations**. A LangGraph-powered agent can also perform controlled document operations through **MCP tools**, with **human-in-the-loop approval** for anything sensitive. Heavy document processing runs asynchronously on **Celery workers backed by Redis**, so the API stays fast under load.

---

## 📑 Table of Contents

- [Why This Project](#-why-this-project)
- [Key Features](#-key-features)
- [Architecture](#-architecture)
- [RAG Pipeline](#-rag-pipeline)
- [Asynchronous Processing](#-asynchronous-processing-celery--redis)
- [Technology Stack](#-technology-stack)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [API Reference](#-api-reference)
- [Role-Based Access Control](#-role-based-access-control-rbac)
- [MCP Tools](#-mcp-tools)
- [Human-in-the-Loop Workflow](#-human-in-the-loop-workflow)
- [Audit Logging](#-audit-logging)
- [Health & Observability](#-health--observability)
- [Retrieval Evaluation](#-retrieval-evaluation)
- [Security](#-security)
- [Project Status](#-project-status)
- [Roadmap](#-roadmap)
- [Author](#-author)

---

## 🎯 Why This Project

Company knowledge is scattered across PDFs and Word files, and generic chatbots can't be trusted with it. This project addresses the real problems of deploying AI inside an organization:

| Problem | How this project solves it |
|---|---|
| Data from different companies must never mix | **Strict multi-tenant isolation** at the organization level |
| LLM answers can be hallucinated | **RAG with citations** so every answer points to its sources |
| Not everyone should access or change everything | **JWT auth + RBAC** enforced server-side |
| AI agents taking actions is risky | **MCP tools + human approval** for sensitive operations |
| Large documents block the API | **Celery + Redis** background processing with job tracking |
| Compliance and accountability | **Audit logs** for sensitive activity |

---

## ✨ Key Features

- **Multi-Tenant Architecture:** Complete organization-level data isolation across documents, vectors, users, jobs, and logs.
- **Authentication & Authorization:** JWT authentication, Argon2 password hashing, and role-based access control (RBAC).
- **Organization & User Management:** Create organizations, invite users, assign roles, and view organization statistics.
- **Document Management:** Upload, list, inspect, and delete PDF and DOCX documents.
- **Asynchronous Ingestion:** Document extraction, chunking, and embedding run in **Celery workers** with **Redis** as the broker, tracked through a Processing Jobs API.
- **RAG Pipeline:** Extraction → chunking → embeddings → pgvector storage → semantic retrieval → answer generation.
- **Citation-Based Answers:** Every AI answer returns the retrieved chunks it was grounded on.
- **LangGraph Agent:** Intent classification routes requests between knowledge retrieval and action workflows.
- **MCP Integration:** Company document operations exposed as secure tools for AI agents.
- **Human-in-the-Loop (HITL):** Destructive actions pause for approval via LangGraph interrupts and persistent checkpoints.
- **Audit Logs:** Queryable record of important actions within an organization.
- **Retrieval Evaluation:** Built-in Precision@K, Recall@K, and Mean Reciprocal Rank (MRR).
- **Health Endpoints:** Liveness, database, and model health checks.
- **Dockerized:** One command starts the API, worker, PostgreSQL (pgvector), and Redis.

---

## 🏗 Architecture

```mermaid
flowchart TD
    C[Client / Frontend] --> API[FastAPI Gateway]
    API --> AUTH[JWT Authentication]
    AUTH --> RBAC[RBAC & Tenant Isolation]

    RBAC --> DOCS[Document Service]
    RBAC --> CHAT[Chat / RAG Service]
    RBAC --> AGENT[LangGraph Agent]
    RBAC --> ADMIN[Org, Users, Jobs, Audit APIs]

    DOCS -->|enqueue task| REDIS[(Redis Broker)]
    REDIS --> WORKER[Celery Worker]
    WORKER --> EXTRACT[Extract → Chunk → Embed]
    EXTRACT --> PG[(PostgreSQL + pgvector)]
    EXTRACT --> STORE[Document Storage]
    WORKER -->|job status| PG

    CHAT --> RET[Semantic Retrieval]
    RET --> PG
    RET --> LLM[Google Gemini]
    LLM --> CIT[Answer + Citations]

    AGENT --> INTENT[Intent Classification]
    INTENT -->|Knowledge query| CHAT
    INTENT -->|Action request| MCP[MCP Tools]
    MCP --> HITL[Human Approval - LangGraph Interrupt]
    HITL --> PG
    HITL --> STORE

    ADMIN --> AUDIT[(Audit Logs)]
    MCP --> AUDIT
```

---

## 🔍 RAG Pipeline

1. **Ingestion:** A user uploads a PDF or DOCX; a processing job is created and queued.
2. **Extraction:** A Celery worker extracts and cleans the document text.
3. **Chunking:** Text is split into overlapping chunks to preserve context.
4. **Embedding Generation:** Chunks are embedded using Google Gemini.
5. **Vector Storage:** Chunks and embeddings are stored in PostgreSQL via pgvector, scoped to the organization.
6. **Retrieval:** Questions are embedded and matched via semantic similarity search.
7. **Generation:** Retrieved context is passed to Gemini to generate a grounded answer.
8. **Citations:** The response includes the source chunks and documents used.
9. **Evaluation:** Retrieval quality is measured with Precision@K, Recall@K, and MRR.

---

## ⚙️ Asynchronous Processing (Celery + Redis)

Document processing is CPU- and network-heavy (parsing, chunking, embedding API calls). Instead of blocking the request, the API:

1. Stores the uploaded file and creates a **processing job**.
2. Publishes a task to **Redis**.
3. Returns immediately so the client is never left waiting.
4. A **Celery worker** picks up the task, runs the pipeline, and updates the job status.
5. Clients track progress through `GET /jobs/` and `GET /jobs/{job_id}`.

This keeps the API responsive, makes processing horizontally scalable (add more workers), and isolates failures to individual jobs.

---

## 🧰 Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python 3.13, FastAPI |
| AI / LLM | Google Gemini (embeddings + generation) |
| RAG | Chunking, Embeddings, Semantic Search, Citations |
| Vector Database | PostgreSQL + pgvector |
| Background Jobs | Celery |
| Message Broker / Cache | Redis |
| ORM & Migrations | SQLAlchemy, Alembic |
| Authentication | JWT, Argon2 |
| Authorization | Role-Based Access Control (RBAC) |
| AI Agent | LangGraph |
| Tool Integration | Model Context Protocol (MCP) |
| Human Approval | LangGraph Interrupts & Checkpointing |
| Document Processing | PyPDF, python-docx |
| Containerization | Docker, Docker Compose |
| Package Management | uv |

---

## 📂 Project Structure

```text
company-knowledge-agent/
│
├── app/
│   ├── agents/          # LangGraph agent, intent routing, workflow nodes
│   ├── api/             # FastAPI routes (auth, users, docs, chat, agent, jobs...)
│   ├── core/            # Config, security, permissions (RBAC), Celery app
│   ├── db/              # Database connection and sessions
│   ├── mcp/             # MCP server and document tools
│   ├── models/          # SQLAlchemy models
│   ├── rag/             # Chunking, embeddings, retrieval, evaluation
│   ├── schemas/         # Pydantic request/response schemas
│   ├── services/        # Business logic and document processing
│   └── tasks/           # Celery background tasks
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

---

## 🚀 Getting Started

### Prerequisites

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- Docker Desktop with Docker Compose
- Google Gemini API key

### 1. Clone the Repository

```bash
git clone https://github.com/Umair13t/company-knowledge-agent.git
cd company-knowledge-agent
```

### 2. Configure Environment Variables

Create a `.env` file in the project root:

```env
# PostgreSQL
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_secure_password
POSTGRES_DB=company_knowledge_agent
DATABASE_URL=postgresql+psycopg://postgres:your_secure_password@localhost:5432/company_knowledge_agent

# Redis / Celery
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1

# Authentication
JWT_SECRET_KEY=replace_with_a_strong_random_secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# AI
GEMINI_API_KEY=your_gemini_api_key
EMBEDDING_MODEL=gemini-embedding-2
EMBEDDING_DIMENSIONS=768
GENERATION_MODEL=gemini-3.8-flash
```

> ⚠️ Never commit your `.env` file or expose API keys and database credentials.
> Inside Docker Compose, use service hostnames (e.g. `redis`, `db`) instead of `localhost`.

### 3. Run with Docker Compose (Recommended)

```bash
docker compose up --build
```

This starts:

| Service | Purpose |
|---|---|
| `api` | FastAPI application |
| `worker` | Celery worker for document processing |
| `db` | PostgreSQL with pgvector |
| `redis` | Message broker for Celery |

Docker Compose waits for database health, applies migrations, then starts the API and worker.

| URL | Description |
|---|---|
| http://localhost:8000 | API root |
| http://localhost:8000/docs | Interactive Swagger UI |
| http://localhost:8000/openapi.json | OpenAPI 3.1 specification |

### 4. Run Locally (Optional)

```bash
# Install dependencies
uv sync

# Apply database migrations
uv run --project . alembic upgrade head

# Start the API
uv run --project . uvicorn main:app --reload

# In a second terminal, start the Celery worker
uv run --project . celery -A app.core.celery_app worker --loglevel=info
```

Make sure PostgreSQL (with pgvector) and Redis are running locally.

---

## 📡 API Reference

Full interactive documentation is available at `/docs`. Most endpoints require a Bearer token (click **Authorize** in Swagger).

### 🔐 Authentication

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Register a new organization and its first user |
| POST | `/auth/login` | Authenticate and receive an access token |

### 🏢 Organizations

| Method | Endpoint | Description |
|---|---|---|
| POST | `/organizations/` | Create an organization |
| GET | `/organizations/me` | Get the current user's organization |
| GET | `/organizations/me/stats` | Get organization statistics |

### 👥 User Management

| Method | Endpoint | Description |
|---|---|---|
| GET | `/users/` | List users in the organization |
| POST | `/users/` | Create a user |
| PATCH | `/users/{user_id}/role` | Update a user's role |
| DELETE | `/users/{user_id}` | Delete a user |

### 📄 Documents

| Method | Endpoint | Description |
|---|---|---|
| POST | `/documents/` | Upload a document (PDF/DOCX) and queue processing |
| GET | `/documents/` | List documents |
| GET | `/documents/{document_id}` | Get document details |
| DELETE | `/documents/{document_id}` | Remove a document |

### 💬 Chat (RAG)

| Method | Endpoint | Description |
|---|---|---|
| POST | `/chat/search` | Semantic search over document chunks |
| POST | `/chat/ask` | Ask a question and get a cited answer |

### 🤖 AI Agent

| Method | Endpoint | Description |
|---|---|---|
| POST | `/agent/chat` | Chat with the LangGraph agent |
| POST | `/agent/approve` | Approve or reject a pending agent action |

### 📊 RAG Evaluation

| Method | Endpoint | Description |
|---|---|---|
| GET | `/evaluation/retrieval` | Evaluate retrieval quality (Precision@K, Recall@K, MRR) |

### ⚙️ Processing Jobs

| Method | Endpoint | Description |
|---|---|---|
| GET | `/jobs/` | List document processing jobs |
| GET | `/jobs/{job_id}` | Get the status of a processing job |

### 🧾 Audit Logs

| Method | Endpoint | Description |
|---|---|---|
| GET | `/audit-logs/` | Retrieve audit logs for the organization |

### ❤️ System

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API root |
| GET | `/health` | Application health check |
| GET | `/health/database` | Database connectivity check |
| GET | `/health/models` | AI model availability check |
| GET | `/admin/users` | Administrative user listing |

### Example: Ask a Question

```bash
curl -X POST http://localhost:8000/chat/ask \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is our remote work policy?"}'
```

### Example: Talk to the Agent

```bash
curl -X POST http://localhost:8000/agent/chat \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"question": "Delete the outdated onboarding guide"}'
```

The agent responds with a pending approval request and a thread ID, and the action runs only after an authorized user calls `/agent/approve`.

---

## 🛡 Role-Based Access Control (RBAC)

Every request is authenticated via JWT, then authorized against the user's role and organization. Permissions are enforced **server-side**, never trusted from the client or the AI model.

| Capability | Admin | Standard User |
|---|:---:|:---:|
| Search & ask questions | ✅ | ✅ |
| Upload & view documents | ✅ | ✅ |
| Delete documents | ✅ | ❌ |
| Manage users & roles | ✅ | ❌ |
| Approve sensitive agent actions | ✅ | ❌ |
| View audit logs & org stats | ✅ | ❌ |

> Adjust this table to match the exact roles and permissions defined in `app/core/permissions`.

---

## 🔌 MCP Tools

The MCP server exposes document operations to the AI agent:

| Tool | Purpose |
|---|---|
| `search_company_documents` | Semantic search across the organization's documents |
| `get_document_details` | Retrieve metadata for a document |
| `list_company_documents` | List available documents |
| `get_document_chunks` | Retrieve chunks of a specific document |
| `delete_company_document` | Delete a document (requires human approval) |

MCP operations derive the user's identity and organization from the **access token**, so the AI model can never choose arbitrary tenant identifiers.

---

## 🙋 Human-in-the-Loop Workflow

Sensitive actions are never executed immediately.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent (LangGraph)
    participant API as FastAPI
    participant R as Approver
    participant DB as PostgreSQL

    U->>API: "Delete document X"
    API->>A: Classify intent → action request
    A-->>API: Interrupt (checkpoint saved)
    API-->>U: Approval required + thread_id
    R->>API: POST /agent/approve (approve / reject)
    API->>A: Resume from checkpoint
    A->>DB: Execute after authorization checks
    A-->>API: Result
    API-->>U: Final response
```

1. The agent identifies the requested action.
2. LangGraph pauses and persists a checkpoint.
3. The API returns an approval request and thread ID.
4. An authorized user approves or rejects.
5. The workflow resumes from its persisted checkpoint.
6. The operation executes only after approval **and** authorization checks.

---

## 🧾 Audit Logging

Important activity within an organization is recorded and available through `GET /audit-logs/`, supporting accountability, security reviews, and compliance needs. Logs are scoped per organization, so tenants only see their own activity.

---

## 🩺 Health & Observability

| Endpoint | Verifies |
|---|---|
| `/health` | The API process is up |
| `/health/database` | PostgreSQL connectivity |
| `/health/models` | AI model configuration and availability |

These endpoints are suitable for Docker health checks, load balancers, and uptime monitoring.

---

## 📈 Retrieval Evaluation

Retrieval quality is measured through `GET /evaluation/retrieval` using standard information-retrieval metrics:

| Metric | Meaning |
|---|---|
| **Precision@K** | Share of the top-K retrieved chunks that are relevant |
| **Recall@K** | Share of all relevant chunks found within the top-K |
| **MRR** | How high the first relevant result appears on average |

---

## 🔒 Security

- JWT-based authentication
- Argon2 password hashing
- Role-based access control
- Organization-level tenant isolation across data, vectors, jobs, and logs
- Server-side authorization for all MCP operations
- Identity and tenant derived from tokens, never from model output
- Human approval for destructive operations
- Audit logging of sensitive activity
- Environment-based secrets and configuration

---

## 📌 Project Status

**Implemented and tested:**

- Authentication, organizations, user management, and RBAC
- Document upload and asynchronous processing with Celery and Redis
- RAG pipeline with pgvector retrieval and citation-based answers
- MCP tools and LangGraph agent routing
- Approval-based deletion workflow
- Processing jobs, audit logs, and health endpoints
- Docker deployment and Alembic migrations

**Areas for further validation:** retrieval evaluation on larger datasets and additional production hardening.

---

## 🗺 Roadmap

- [ ] Automated unit, integration, and end-to-end tests
- [ ] Larger ground-truth dataset for retrieval evaluation
- [ ] Hybrid search (keyword + vector) and reranking
- [ ] Redis caching for frequent queries and rate limiting
- [ ] Structured logging, metrics, and distributed tracing
- [ ] Celery monitoring (Flower) and automatic retry policies
- [ ] CI/CD pipeline and cloud deployment
- [ ] Support for additional file types and external data sources

---

## 👤 Author

**Umair**

GitHub: [@Umair13t](https://github.com/Umair13t)

Project Repository: [Company Knowledge Agent](https://github.com/Umair13t/company-knowledge-agent)

---

*Built to explore practical AI backend engineering: RAG systems, secure multi-tenant architectures, asynchronous processing, MCP integrations, and agentic workflows.*
