from langgraph.graph import StateGraph, START, END

from app.agents.state import AgentState
from app.agents.nodes import (
    classify_intent,
    knowledge_node,
    action_node,
)


def route_intent(state: AgentState) -> str:
    if state["intent"] == "knowledge":
        return "knowledge"

    if state["intent"] == "action":
        return "action"

    return "unknown"


def unknown_node(state: AgentState) -> dict:
    return {
        "answer": "I could not determine your request.",
        "error": None,
    }


def build_agent_graph(checkpointer=None):
    workflow = StateGraph(AgentState)

    workflow.add_node("classify", classify_intent)
    workflow.add_node("knowledge", knowledge_node)
    workflow.add_node("action", action_node)
    workflow.add_node("unknown", unknown_node)

    workflow.add_edge(START, "classify")

    workflow.add_conditional_edges(
        "classify",
        route_intent,
        {
            "knowledge": "knowledge",
            "action": "action",
            "unknown": "unknown",
        },
    )

    workflow.add_edge("knowledge", END)
    workflow.add_edge("action", END)
    workflow.add_edge("unknown", END)

    return workflow.compile(checkpointer=checkpointer)
