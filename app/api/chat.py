import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.permissions import require_permission
from app.db.session import get_db
from app.models.user import User
from app.schemas.chat import (
    ChatSearchRequest,
    ChatSearchResponse,
    ChatAskRequest,
    ChatAskResponse,
)

from app.rag.answer_generator import generate_rag_answer
from app.rag.retriever import retrieve_relevant_chunks

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("/search", response_model=ChatSearchResponse)
def search_documents(
    request: ChatSearchRequest,
    user: User = Depends(require_permission("chat:use")),
    db: Session = Depends(get_db),
):
    try:
        results = retrieve_relevant_chunks(
            db=db,
            organization_id=user.organization_id,
            query=request.query,
            top_k=request.top_k,
            min_similarity=0.30,
        )

        return ChatSearchResponse(
            query=request.query,
            results=results,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception:
        logger.exception("Document semantic search failed")
        raise HTTPException(
            status_code=500,
            detail="Document search failed",
        )


@router.post("/ask", response_model=ChatAskResponse)
def ask_documents(
    request: ChatAskRequest,
    user: User = Depends(require_permission("chat:use")),
    db: Session = Depends(get_db),
):
    try:
        result = generate_rag_answer(
            db=db,
            organization_id=user.organization_id,
            question=request.query,
            top_k=request.top_k,
        )

        return ChatAskResponse(
            query=request.query,
            answer=result["answer"],
            citations=result["citations"],
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception:
        logger.exception("RAG answer generation failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to generate answer",
        )
