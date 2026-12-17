from typing import TypedDict, Literal
from uuid import UUID


class AgentState(TypedDict):
    # User request and identity
    question: str
    organization_id: UUID
    user_id: str

    # Intent classification
    intent: Literal["knowledge", "action", "unknown"]

    # Agent response
    answer: str
    citations: list[dict]
    tool_result: dict | None
    error: str | None

    # Human-in-the-Loop
    approval_required: bool
    approval_request: dict | None
    approval_decision: Literal["approve", "reject"] | None
