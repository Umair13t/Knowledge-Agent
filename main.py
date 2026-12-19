from contextlib import asynccontextmanager

from app.api.jobs import router as jobs_router
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.api.audit_logs import router as audit_logs_router

from app.db.session import get_db
from app.models.organization import Organization
from app.models.user import User

from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.api.organizations import router as organization_router
from app.api.documents import router as document_router
from app.api.chat import router as chat_router
from app.api.evaluation import router as evaluation_router
from app.api.agent import router as agent_router

from app.core.permissions import require_permission
from app.agents.checkpointer import agent_checkpointer
from app.agents.graph import build_agent_graph


@asynccontextmanager
async def lifespan(app: FastAPI):
    await agent_checkpointer.start()

    app.state.agent_graph = build_agent_graph(
        checkpointer=agent_checkpointer.checkpointer
    )

    try:
        yield
    finally:
        await agent_checkpointer.close()


app = FastAPI(
    title="Company Knowledge Agent API",
    description="AI-powered company knowledge and action platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth_router)
app.include_router(organization_router)
app.include_router(users_router)
app.include_router(document_router)
app.include_router(chat_router)
app.include_router(evaluation_router)
app.include_router(agent_router)
app.include_router(jobs_router)
app.include_router(audit_logs_router)


@app.get("/")
async def root():
    return {
        "message": "Company Knowledge Agent API is running",
        "status": "healthy",
    }


@app.get("/health")
async def health_check():
    return {"status": "ok"}


@app.get("/health/database")
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"database": "connected", "status": "healthy"}


@app.get("/health/models")
def models_health():
    return {
        "organization": Organization.__tablename__,
        "user": User.__tablename__,
        "status": "loaded",
    }


@app.get("/admin/users")
def admin_users(user=Depends(require_permission("users:read"))):
    return {"message": "Access granted"}
