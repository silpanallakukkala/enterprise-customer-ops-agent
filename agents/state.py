from typing import TypedDict

from langchain_core.messages import BaseMessage


class AgentState(TypedDict, total=False):
    messages: list[BaseMessage]
    user_id: str
    thread_id: str
    next_agent: str
    order_id: str
    refund_amount: float
    refund_reason: str
    pending_ticket_id: str
    approval_status: str
    final_response: str

