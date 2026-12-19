import logging
from uuid import uuid4, UUID
from typing import Literal

from app.core.permissions import require_permission, check_user_permission
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from langgraph.types import Command

from app.api.dependencies import get_access_token
from app.core.permissions import require_permission
from app.models.user import User
from app.agents.state import AgentState
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.services.audit_service import record_audit_event

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/agent", tags=["AI Agent"])


class AgentChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)


class ApprovalRequest(BaseModel):
    thread_id: str
    decision: Literal["approve", "reject"]


@router.post("/chat")
async def agent_chat(
    request: AgentChatRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("chat:use")),
    access_token: str = Depends(get_access_token),
):
    graph = http_request.app.state.agent_graph
    thread_id = str(uuid4())

    initial_state: AgentState = {
        "question": request.question,
        "organization_id": user.organization_id,
        "user_id": str(user.id),
        "intent": "unknown",
        "answer": "",
        "citations": [],
        "tool_result": None,
        "error": None,
        "approval_required": False,
        "approval_request": None,
        "approval_decision": None,
    }

    config = {
        "configurable": {
            "thread_id": thread_id,
            "access_token": access_token,
        }
    }

    try:
        result = await graph.ainvoke(initial_state, config=config)

        interrupts = result.get("__interrupt__", [])

        if interrupts:
            record_audit_event(
                db,
                user.organization_id,
                user.id,
                "agent.chat",
                "success",
                "agent_thread",
                thread_id,
                {"status": "pending_approval"},
                http_request,
            )
            db.commit()
            approval_data = interrupts[0].value

            return {
                "success": True,
                "status": "pending_approval",
                "thread_id": thread_id,
                "approval_request": approval_data,
                "answer": "Document deletion is waiting for your approval.",
            }

        record_audit_event(
            db,
            user.organization_id,
            user.id,
            "agent.chat",
            "failure" if result.get("error") else "success",
            "agent_thread",
            thread_id,
            {"intent": result.get("intent"), "status": "completed"},
            http_request,
        )
        db.commit()

        return {
            "success": result.get("error") is None,
            "status": "completed",
            "thread_id": thread_id,
            "intent": result.get("intent"),
            "answer": result.get("answer"),
            "citations": result.get("citations", []),
            "tool_result": result.get("tool_result"),
            "error": (
                "Agent could not complete the request." if result.get("error") else None
            ),
        }

    except Exception:
        logger.exception("AI Agent execution failed")
        raise HTTPException(
            status_code=500,
            detail="AI Agent execution failed",
        )


@router.post("/approve")
async def approve_agent_action(
    request: ApprovalRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("agent:approve")),
    access_token: str = Depends(get_access_token),
):
    try:
        UUID(request.thread_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid thread_id")

    if not check_user_permission(user, "documents:delete"):
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to delete documents",
        )

    graph = http_request.app.state.agent_graph

    config = {
        "configurable": {
            "thread_id": request.thread_id,
            "access_token": access_token,
        }
    }

    try:
        snapshot = await graph.aget_state(config)

        if not snapshot.values:
            raise HTTPException(
                status_code=404,
                detail="Approval request not found",
            )

        if str(snapshot.values.get("organization_id")) != str(user.organization_id):
            raise HTTPException(status_code=403, detail="Access denied")

        pending_interrupts = [
            item for task in snapshot.tasks for item in task.interrupts
        ]

        if not pending_interrupts:
            raise HTTPException(
                status_code=409,
                detail="No pending approval for this request",
            )

        approval_data = pending_interrupts[0].value

        requester_id = str(approval_data.get("requested_by"))
        approval_org_id = str(approval_data.get("organization_id"))

        if approval_data.get("type") != "document_deletion" or approval_org_id != str(
            user.organization_id
        ):
            raise HTTPException(
                status_code=403,
                detail="Approval ownership mismatch",
            )

        # Independent approval: requester cannot approve their own action.
        if requester_id == str(user.id):
            raise HTTPException(
                status_code=403,
                detail="You cannot approve your own deletion request",
            )

        result = await graph.ainvoke(
            Command(resume={"decision": request.decision}),
            config=config,
        )

        if result.get("__interrupt__"):
            raise HTTPException(
                status_code=409,
                detail="Approval workflow is still pending",
            )
        record_audit_event(
            db,
            user.organization_id,
            user.id,
            f"agent.approval.{request.decision}",
            "success",
            "agent_thread",
            request.thread_id,
            {"decision": request.decision},
            http_request,
        )
        db.commit()
        return {
            "success": result.get("error") is None,
            "status": "completed",
            "decision": request.decision,
            "approved_by": str(user.id),
            "answer": result.get("answer"),
            "tool_result": result.get("tool_result"),
            "error": ("Action could not be completed" if result.get("error") else None),
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Approval execution failed")
        raise HTTPException(
            status_code=500,
            detail="Approval execution failed",
        )
