import logging
import sqlite3
import uuid
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from pydantic import Field


ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")
DB_PATH = ROOT_DIR / "data" / "customer_ops.db"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("customer_ops_mcp")

mcp = FastMCP("Enterprise Customer Operations")


def _connection() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise RuntimeError(
            f"Database not found at {DB_PATH}. Run: python scripts/init_db.py"
        )
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@mcp.tool()
def get_order_status(order_id: str = Field(min_length=1, max_length=64)) -> dict[str, Any]:
    """Get order details for a validated order ID."""
    normalized_order_id = order_id.strip()
    if not normalized_order_id:
        return {"error": "order_id must not be empty"}

    with _connection() as connection:
        row = connection.execute(
            """
            SELECT o.order_id, o.user_id, o.item_name, o.amount_inr,
                   o.status, o.delivered_at, u.name, u.email, u.phone
            FROM orders AS o
            JOIN users AS u ON u.user_id = o.user_id
            WHERE o.order_id = ?
            """,
            (normalized_order_id,),
        ).fetchone()

    if row is None:
        return {"error": "order_not_found", "order_id": normalized_order_id}
    return dict(row)


@mcp.tool()
def initiate_refund(
    order_id: str = Field(min_length=1, max_length=64),
    amount_inr: float = Field(gt=0),
    reason: str = Field(min_length=3, max_length=500),
) -> dict[str, Any]:
    """Create a refund ticket and mark a matching order as REFUND_REQUESTED."""
    normalized_order_id = order_id.strip()
    normalized_reason = reason.strip()

    if not normalized_order_id:
        return {"error": "order_id must not be empty"}
    if not normalized_reason:
        return {"error": "reason must not be empty"}

    with _connection() as connection:
        order = connection.execute(
            """
            SELECT order_id, user_id, amount_inr
            FROM orders
            WHERE order_id = ?
            """,
            (normalized_order_id,),
        ).fetchone()

        if order is None:
            return {"error": "order_not_found", "order_id": normalized_order_id}
        if amount_inr > float(order["amount_inr"]):
            return {
                "error": "refund_amount_exceeds_order",
                "order_amount_inr": float(order["amount_inr"]),
            }

        ticket_id = f"REF-{uuid.uuid4().hex[:12].upper()}"
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        connection.execute(
            """
            INSERT INTO refund_tickets
                (ticket_id, order_id, user_id, amount_inr, reason, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ticket_id,
                normalized_order_id,
                order["user_id"],
                amount_inr,
                normalized_reason,
                "REQUESTED",
                created_at,
            ),
        )
        connection.execute(
            "UPDATE orders SET status = 'REFUND_REQUESTED' WHERE order_id = ?",
            (normalized_order_id,),
        )

    return {
        "ticket_id": ticket_id,
        "order_id": normalized_order_id,
        "amount_inr": amount_inr,
        "status": "REQUESTED",
    }


@mcp.tool()
def send_notification(
    user_email: str = Field(min_length=3, max_length=320),
    subject: str = Field(min_length=1, max_length=200),
    message: str = Field(min_length=1, max_length=5000),
) -> dict[str, Any]:
    """Simulate sending a confirmation email and log the delivery."""
    normalized_email = user_email.strip()
    normalized_subject = subject.strip()
    normalized_message = message.strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized_email):
        return {"error": "invalid_email"}
    if not normalized_subject or not normalized_message:
        return {"error": "subject and message must not be empty"}

    logger.info(
        "SIMULATED EMAIL | to=%s | subject=%s | message=%s",
        normalized_email,
        normalized_subject,
        normalized_message,
    )
    return {
        "status": "simulated",
        "recipient": normalized_email,
        "subject": normalized_subject,
    }


if __name__ == "__main__":
    mcp.run()

