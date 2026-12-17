from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.permissions import require_permission
from app.rag.evaluation_runner import run_retrieval_evaluation

router = APIRouter(
    prefix="/evaluation",
    tags=["RAG Evaluation"],
)


@router.get("/retrieval")
def evaluate_rag_retrieval(
    top_k: int = Query(default=5, ge=1, le=20),
    user=Depends(require_permission("users:read")),
    db: Session = Depends(get_db),
):
    return run_retrieval_evaluation(
        db=db,
        organization_id=user.organization_id,
        top_k=top_k,
    )
