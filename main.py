from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.session import get_db
from app.models.organization import Organization
from app.models.user import User

from app.api.auth import router as auth_router
from app.api.organizations import router as organization_router
from app.api.dependencies import get_current_user
from app.core.permissions import require_permission
from app.api.documents import router as document_router
from app.api.chat import router as chat_router
from app.api.evaluation import router as evaluation_router
from app.api.agent import router as agent_router
from contextlib import asynccontextmanager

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


@app.get("/")
async def root():
    return {"message": "Company Knowledge Agent API is running", "status": "healthy"}


@app.get("/auth/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": str(current_user.id),
        "name": current_user.name,
        "email": current_user.email,
        "organization_id": str(current_user.organization_id),
        "role": current_user.role,
    }


app.include_router(organization_router)
app.include_router(document_router)
app.include_router(chat_router)
app.include_router(evaluation_router)
app.include_router(agent_router)


@app.get("/health")
async def health_check():
    return {"status": "ok"}


@app.get("/health/database")
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))

    return {"database": "connected", "status": "healthy"}


@app.get("/admin/users")
def admin_users(user=Depends(require_permission("users:read"))):
    return {"message": "Access granted"}


@app.get("/health/models")
def models_health():
    return {
        "organization": Organization.__tablename__,
        "user": User.__tablename__,
        "status": "loaded",
    }


app.include_router(auth_router)
