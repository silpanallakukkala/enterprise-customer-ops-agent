import os
import sqlite3
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, StateGraph
from langgraph.types import Command

from agents.state import AgentState
from agents.supervisor import supervisor
from agents.workers import (
    list_pending_refunds,
    order_tracker,
    policy_agent,
    refund_specialist,
)


ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(ROOT_DIR, ".env"))
CHECKPOINT_DB = os.path.join(ROOT_DIR, "data", "checkpoints.db")
os.makedirs(os.path.dirname(CHECKPOINT_DB), exist_ok=True)

_checkpoint_connection = sqlite3.connect(CHECKPOINT_DB, check_same_thread=False)
_checkpointer = SqliteSaver(_checkpoint_connection)

_builder = StateGraph(AgentState)
_builder.add_node("supervisor", supervisor)
_builder.add_node("order_tracker", order_tracker)
_builder.add_node("refund_specialist", refund_specialist)
_builder.add_node("policy_agent", policy_agent)
_builder.set_entry_point("supervisor")


def _route(state: AgentState) -> str:
    route = state.get("next_agent", "FINISH")
    if route in {"order_tracker", "refund_specialist", "policy_agent"}:
        return route
    return END


_builder.add_conditional_edges(
    "supervisor",
    _route,
    {
        "order_tracker": "order_tracker",
        "refund_specialist": "refund_specialist",
        "policy_agent": "policy_agent",
        END: END,
    },
)
_builder.add_edge("order_tracker", END)
_builder.add_edge("refund_specialist", END)
_builder.add_edge("policy_agent", END)

customer_ops_graph = _builder.compile(checkpointer=_checkpointer)


def _config(thread_id: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": thread_id}}


def _interrupt_details(result: dict[str, Any]) -> dict[str, Any] | None:
    interrupts = result.get("__interrupt__", ())
    if interrupts:
        for interruption in interrupts:
            payload = getattr(interruption, "value", interruption)
            if isinstance(payload, dict):
                return payload
    return None


def run_chat_turn(user_id: str, thread_id: str, message: str) -> dict[str, Any]:
    if not user_id.strip():
        raise ValueError("user_id must not be empty")
    if not thread_id.strip():
        raise ValueError("thread_id must not be empty")
    if not message.strip():
        raise ValueError("message must not be empty")

    result = customer_ops_graph.invoke(
        {
            "messages": [HumanMessage(content=message.strip())],
            "user_id": user_id.strip(),
            "thread_id": thread_id.strip(),
            "next_agent": "",
        },
        config=_config(thread_id),
    )

    pending = _interrupt_details(result)
    if pending:
        return {
            "status": "PENDING_APPROVAL",
            "thread_id": thread_id,
            "pending": pending,
        }

    return {
        "status": "COMPLETED",
        "thread_id": thread_id,
        "reply": result.get("final_response", "No response was generated."),
        "approval_status": result.get("approval_status"),
    }


def resume_approval(
    thread_id: str,
    approved: bool,
    admin_notes: str = "",
) -> dict[str, Any]:
    result = customer_ops_graph.invoke(
        Command(
            resume={
                "approved": bool(approved),
                "admin_notes": admin_notes.strip(),
            }
        ),
        config=_config(thread_id),
    )
    pending = _interrupt_details(result)
    if pending:
        return {
            "status": "PENDING_APPROVAL",
            "thread_id": thread_id,
            "pending": pending,
        }
    return {
        "status": "COMPLETED",
        "thread_id": thread_id,
        "reply": result.get("final_response", ""),
        "approval_status": result.get("approval_status"),
    }

