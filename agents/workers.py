import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage
from langchain_ollama import ChatOllama
from langgraph.types import interrupt
import os

from dotenv import load_dotenv

from agents.state import AgentState
from memory.mem0_manager import save_user_memory
from mcp_server.server import get_order_status, initiate_refund, send_notification
from rag.retriever import retrieve_policy_docs


ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(ROOT_DIR, ".env"))
LLM_MODEL = os.getenv("LLM_MODEL", "llama3.2:latest")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
REFUND_THRESHOLD = float(os.getenv("REFUND_APPROVAL_THRESHOLD", "2000"))
DB_PATH = os.path.join(ROOT_DIR, "data", "customer_ops.db")

_llm = ChatOllama(
    model=LLM_MODEL,
    base_url=OLLAMA_BASE_URL,
    temperature=0,
)


def _latest_human_message(state: AgentState) -> str:
    for message in reversed(state.get("messages", [])):
        if isinstance(message, HumanMessage):
            return str(message.content)
    return ""


def _extract_order_id(text: str) -> str:
    match = re.search(r"\bORD-[A-Z0-9-]+\b", text, re.IGNORECASE)
    return match.group(0).upper() if match else ""


def _extract_refund_reason(text: str) -> str:
    match = re.search(
        r"(?:because|reason(?: is)?|due to)\s+(.+?)(?:[.!?]?$)",
        text,
        re.IGNORECASE,
    )
    if match:
        return match.group(1).strip()[:500]
    lowered = text.lower()
    if "broken" in lowered or "damaged" in lowered or "defective" in lowered:
        return "Damaged or defective item"
    return "Customer requested refund"


def order_tracker(state: AgentState) -> dict[str, Any]:
    message = _latest_human_message(state)
    order_id = state.get("order_id") or _extract_order_id(message)
    if not order_id:
        response = "Please provide the order ID, for example ORD-101."
        return {
            "order_id": "",
            "final_response": response,
            "messages": state.get("messages", []) + [AIMessage(content=response)],
        }

    details = get_order_status(order_id)
    if "error" in details:
        response = f"I could not find order {order_id}."
    else:
        response = (
            f"Order {order_id} ({details['item_name']}) is currently "
            f"{details['status']}. Amount: INR {float(details['amount_inr']):,.2f}."
        )
    return {
        "order_id": order_id,
        "final_response": response,
        "messages": state.get("messages", []) + [AIMessage(content=response)],
    }


def policy_agent(state: AgentState) -> dict[str, Any]:
    message = _latest_human_message(state)
    docs = retrieve_policy_docs(message, top_k=3)
    context = "\n\n".join(
        f"[Source: {doc['source']} | Section: {doc['section']}]\n{doc['text']}"
        for doc in docs
    )
    prompt = (
        "Answer the customer's policy question using only the provided policy context. "
        "Add source citations in [Source: filename | Section: section] format. "
        "If the context is insufficient, say so clearly.\n\n"
        f"Policy context:\n{context}\n\nCustomer question: {message}"
    )
    try:
        answer = str(_llm.invoke(prompt).content).strip()
    except Exception as exc:
        answer = "I could not answer the policy question because the local model is unavailable."
        if docs:
            answer += "\n\n" + context
        answer += f"\n\nModel error: {exc}"

    return {
        "final_response": answer,
        "messages": state.get("messages", []) + [AIMessage(content=answer)],
    }


def _ensure_pending_table() -> None:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS pending_refunds (
                thread_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                order_id TEXT NOT NULL,
                amount_inr REAL NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL,
                admin_notes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )


def _save_pending(
    thread_id: str,
    user_id: str,
    order_id: str,
    amount_inr: float,
    reason: str,
) -> None:
    _ensure_pending_table()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """
            INSERT INTO pending_refunds
                (thread_id, user_id, order_id, amount_inr, reason, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'PENDING_APPROVAL', ?, ?)
            ON CONFLICT(thread_id) DO UPDATE SET
                user_id=excluded.user_id,
                order_id=excluded.order_id,
                amount_inr=excluded.amount_inr,
                reason=excluded.reason,
                status='PENDING_APPROVAL',
                admin_notes=NULL,
                updated_at=excluded.updated_at
            """,
            (thread_id, user_id, order_id, amount_inr, reason, now, now),
        )


def _update_pending(thread_id: str, status: str, admin_notes: str = "") -> None:
    _ensure_pending_table()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """
            UPDATE pending_refunds
            SET status = ?, admin_notes = ?, updated_at = ?
            WHERE thread_id = ?
            """,
            (status, admin_notes, now, thread_id),
        )


def list_pending_refunds() -> list[dict[str, Any]]:
    _ensure_pending_table()
    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT thread_id, user_id, order_id, amount_inr, reason,
                   status, admin_notes, created_at, updated_at
            FROM pending_refunds
            WHERE status = 'PENDING_APPROVAL'
            ORDER BY created_at DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def refund_specialist(state: AgentState) -> dict[str, Any]:
    message = _latest_human_message(state)
    order_id = state.get("order_id") or _extract_order_id(message)
    reason = state.get("refund_reason") or _extract_refund_reason(message)
    user_id = state.get("user_id", "")
    thread_id = state.get("thread_id", "")

    if not order_id:
        response = "Please provide the order ID for the refund, for example ORD-101."
        return {
            "refund_reason": reason,
            "approval_status": "NOT_STARTED",
            "final_response": response,
            "messages": state.get("messages", []) + [AIMessage(content=response)],
        }

    order = get_order_status(order_id)
    if "error" in order:
        response = f"I could not find order {order_id}, so no refund was initiated."
        return {
            "order_id": order_id,
            "refund_reason": reason,
            "approval_status": "NOT_FOUND",
            "final_response": response,
            "messages": state.get("messages", []) + [AIMessage(content=response)],
        }

    amount = float(order["amount_inr"])
    if amount < REFUND_THRESHOLD:
        ticket = initiate_refund(order_id, amount, reason)
        if "error" in ticket:
            response = f"The refund could not be initiated: {ticket['error']}."
        else:
            send_notification(
                order["email"],
                "Refund confirmation",
                f"Refund {ticket['ticket_id']} for order {order_id} was auto-approved "
                f"for INR {amount:,.2f}.",
            )
            save_user_memory(
                user_id,
                f"Refund ticket {ticket['ticket_id']} was auto-approved for order {order_id}.",
            )
            response = (
                f"Refund approved instantly for order {order_id}. "
                f"Ticket {ticket['ticket_id']} for INR {amount:,.2f} has been created."
            )
        return {
            "order_id": order_id,
            "refund_amount": amount,
            "refund_reason": reason,
            "pending_ticket_id": ticket.get("ticket_id", "") if "ticket" in locals() else "",
            "approval_status": "APPROVED" if "error" not in ticket else "FAILED",
            "final_response": response,
            "messages": state.get("messages", []) + [AIMessage(content=response)],
        }

    _save_pending(thread_id, user_id, order_id, amount, reason)
    approval = interrupt(
        {
            "status": "PENDING_APPROVAL",
            "thread_id": thread_id,
            "order_id": order_id,
            "amount_inr": amount,
            "reason": reason,
        }
    )

    approved = bool(isinstance(approval, dict) and approval.get("approved") is True)
    admin_notes = (
        str(approval.get("admin_notes", "")).strip()
        if isinstance(approval, dict)
        else ""
    )
    if not approved:
        _update_pending(thread_id, "REJECTED", admin_notes)
        response = (
            f"Refund for order {order_id} was rejected by the supervisor."
            + (f" Notes: {admin_notes}" if admin_notes else "")
        )
        return {
            "order_id": order_id,
            "refund_amount": amount,
            "refund_reason": reason,
            "approval_status": "REJECTED",
            "final_response": response,
            "messages": state.get("messages", []) + [AIMessage(content=response)],
        }

    ticket = initiate_refund(order_id, amount, reason)
    if "error" in ticket:
        _update_pending(thread_id, "FAILED", admin_notes)
        response = f"The approved refund could not be completed: {ticket['error']}."
        return {
            "order_id": order_id,
            "refund_amount": amount,
            "refund_reason": reason,
            "approval_status": "FAILED",
            "final_response": response,
            "messages": state.get("messages", []) + [AIMessage(content=response)],
        }

    send_notification(
        order["email"],
        "Refund approved",
        f"Supervisor approved refund {ticket['ticket_id']} for order {order_id} "
        f"for INR {amount:,.2f}.",
    )
    save_user_memory(
        user_id,
        f"Supervisor approved refund ticket {ticket['ticket_id']} for order {order_id}. "
        f"Admin notes: {admin_notes}",
    )
    _update_pending(thread_id, "APPROVED", admin_notes)
    response = (
        f"Supervisor approved refund for order {order_id}. "
        f"Ticket {ticket['ticket_id']} for INR {amount:,.2f} has been created."
    )
    return {
        "order_id": order_id,
        "refund_amount": amount,
        "refund_reason": reason,
        "pending_ticket_id": ticket["ticket_id"],
        "approval_status": "APPROVED",
        "final_response": response,
        "messages": state.get("messages", []) + [AIMessage(content=response)],
    }

