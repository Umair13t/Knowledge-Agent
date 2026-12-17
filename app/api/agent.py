import logging
from uuid import uuid4, UUID
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from langgraph.types import Command

from app.api.dependencies import get_access_token
from app.core.permissions import require_permission
from app.models.user import User
from app.agents.state import AgentState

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
            approval_data = interrupts[0].value

            return {
                "success": True,
                "status": "pending_approval",
                "thread_id": thread_id,
                "approval_request": approval_data,
                "answer": "Document deletion is waiting for your approval.",
            }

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
    user: User = Depends(require_permission("chat:use")),
    access_token: str = Depends(get_access_token),
):
    try:
        UUID(request.thread_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid thread_id")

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
            raise HTTPException(status_code=404, detail="Approval request not found")

        if str(snapshot.values.get("user_id")) != str(user.id) or str(
            snapshot.values.get("organization_id")
        ) != str(user.organization_id):
            raise HTTPException(status_code=403, detail="Access denied")

        pending_interrupts = [
            interrupt for task in snapshot.tasks for interrupt in task.interrupts
        ]

        if not pending_interrupts:
            raise HTTPException(
                status_code=409,
                detail="No pending approval for this request",
            )

        approval_data = pending_interrupts[0].value

        if (
            approval_data.get("type") != "document_deletion"
            or approval_data.get("requested_by") != str(user.id)
            or approval_data.get("organization_id") != str(user.organization_id)
        ):
            raise HTTPException(status_code=403, detail="Approval ownership mismatch")

        result = await graph.ainvoke(
            Command(resume={"decision": request.decision}),
            config=config,
        )

        if result.get("__interrupt__"):
            raise HTTPException(
                status_code=409,
                detail="Approval workflow is still pending",
            )

        return {
            "success": result.get("error") is None,
            "status": "completed",
            "decision": request.decision,
            "answer": result.get("answer"),
            "tool_result": result.get("tool_result"),
            "error": result.get("error"),
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Approval execution failed")
        raise HTTPException(
            status_code=500,
            detail="Approval execution failed",
        )
