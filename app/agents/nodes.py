import json
import logging
import re
import sys
import os
from pathlib import Path

from app.core.config import settings
from langgraph.types import interrupt
from langchain_core.runnables import RunnableConfig
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.agents.state import AgentState
from app.db.session import SessionLocal
from app.core.config import settings
from app.rag.answer_generator import generate_rag_answer
from app.services.llm_service import get_llm_client
from google.genai import errors

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

READ_ONLY_TOOLS = {
    "search_company_documents",
    "get_document_details",
    "list_company_documents",
    "get_document_chunks",
}


def classify_intent(state: AgentState) -> dict:
    question = state["question"]
    normalized = question.lower()

    action_keywords = (
        "list documents",
        "list all documents",
        "show documents",
        "show all documents",
        "uploaded documents",
        "document details",
        "details of document",
        "details for document",
        "get document details",
        "get details of document",
        "document chunks",
        "show document chunks",
        "get document chunks",
        "delete document",
        "remove document",
        "search company documents",
        "search documents",
    )

    if any(keyword in normalized for keyword in action_keywords):
        return {"intent": "action"}

    prompt = f"""
Classify the user request into exactly one category.

knowledge: Questions about company document contents.
action: Operations on company resources.
unknown: Unrelated or unclear requests.

User request:
{question}

Return only: knowledge, action, or unknown.
"""

    client = get_llm_client()

    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=settings.GENERATION_MODEL,
                contents=prompt,
            )
            intent = (response.text or "").strip().lower()

            if intent in {"knowledge", "action", "unknown"}:
                return {"intent": intent}

            break

        except errors.ServerError:
            if attempt == 2:
                break

    return {"intent": "unknown"}


def knowledge_node(state: AgentState) -> dict:
    db = SessionLocal()
    try:
        result = generate_rag_answer(
            db=db,
            organization_id=state["organization_id"],
            question=state["question"],
        )
        return {
            "answer": result["answer"],
            "citations": result["citations"],
            "error": None,
        }
    finally:
        db.close()


def select_mcp_tool(question: str) -> tuple[str | None, dict]:
    normalized = question.lower().strip()

    match = re.search(
        r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-" r"[0-9a-f]{4}-[0-9a-f]{12}\b",
        normalized,
    )
    document_id = match.group(0) if match else None

    if "delete document" in normalized or "remove document" in normalized:
        return "delete_company_document", {"document_id": document_id}

    if any(
        p in normalized
        for p in (
            "document chunks",
            "chunks of document",
            "chunks for document",
            "show chunks",
            "show me chunks",
            "show me the chunks",
            "get chunks",
            "retrieve chunks",
        )
    ):
        return "get_document_chunks", {"document_id": document_id}

    if any(
        p in normalized
        for p in (
            "details of document",
            "details for document",
            "document details",
            "get document details",
        )
    ):
        return "get_document_details", {"document_id": document_id}

    if any(
        p in normalized
        for p in (
            "list documents",
            "list all documents",
            "show documents",
            "show all documents",
            "uploaded documents",
        )
    ):
        return "list_company_documents", {}

    if "search company documents" in normalized or "search documents" in normalized:
        return "search_company_documents", {"query": question}

    return None, {}


def _extract_result(result) -> dict:
    structured = getattr(result, "structuredContent", None)

    if structured is not None:
        return structured

    return {"content": [getattr(item, "text", str(item)) for item in result.content]}


async def action_node(
    state: AgentState,
    config: RunnableConfig,
) -> dict:
    access_token = config.get("configurable", {}).get("access_token")

    if not access_token:
        return {
            "answer": "Authentication token is missing.",
            "error": "Missing access token",
        }

    tool_name, arguments = select_mcp_tool(state["question"])

    if not tool_name:
        return {
            "answer": "Please clarify which document operation you want.",
            "error": "No matching MCP tool found.",
        }

    if tool_name in {
        "get_document_details",
        "get_document_chunks",
        "delete_company_document",
    } and not arguments.get("document_id"):
        return {
            "answer": "Please provide a valid document ID.",
            "error": "Missing document_id",
        }

    # Human-in-the-Loop: pause before any deletion.
    if tool_name == "delete_company_document":
        approval = interrupt(
            {
                "type": "document_deletion",
                "message": "Approval required before deleting this document.",
                "document_id": arguments["document_id"],
                "requested_by": state["user_id"],
                "organization_id": str(state["organization_id"]),
                "question": state["question"],
            }
        )

        decision = approval.get("decision") if isinstance(approval, dict) else approval

        if decision != "approve":
            return {
                "approval_required": False,
                "approval_decision": "reject",
                "answer": "Document deletion was rejected. No document was deleted.",
                "error": None,
            }

    # Common MCP execution for read-only tools and approved deletion.
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp.server"],
        cwd=str(PROJECT_ROOT),
        env={
            **os.environ,
            "DATABASE_URL": settings.DATABASE_URL,
            "JWT_SECRET_KEY": settings.JWT_SECRET_KEY,
            "GEMINI_API_KEY": settings.GEMINI_API_KEY,
        },
    )

    try:
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                available = await session.list_tools()
                available_names = {tool.name for tool in available.tools}

                if tool_name not in available_names:
                    raise ValueError("Requested MCP tool is unavailable")

                if (
                    tool_name not in READ_ONLY_TOOLS
                    and tool_name != "delete_company_document"
                ):
                    raise PermissionError("Tool execution is not authorized")

                arguments["access_token"] = access_token

                result = await session.call_tool(
                    name=tool_name,
                    arguments=arguments,
                )

                if result.isError:
                    raise RuntimeError("MCP tool execution failed")

                tool_result = _extract_result(result)

                return {
                    "tool_result": tool_result,
                    "answer": json.dumps(tool_result, default=str),
                    "approval_required": False,
                    "approval_decision": (
                        "approve" if tool_name == "delete_company_document" else None
                    ),
                    "error": None,
                }

    except Exception:
        logger.exception("MCP action execution failed")

        return {
            "answer": "The requested action could not be completed.",
            "tool_result": None,
            "approval_required": False,
            "approval_decision": None,
            "error": "MCP tool execution failed",
        }
