import json
import os
import re
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_ollama import ChatOllama

from agents.state import AgentState


ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(ROOT_DIR, ".env"))

LLM_MODEL = os.getenv("LLM_MODEL", "llama3.2:latest")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

_llm = ChatOllama(
    model=LLM_MODEL,
    base_url=OLLAMA_BASE_URL,
    temperature=0,
)


def _latest_message(state: AgentState) -> str:
    for message in reversed(state.get("messages", [])):
        if isinstance(message, HumanMessage):
            return str(message.content)
    return ""


def route_by_keywords(message: str) -> str:
    lowered = message.lower()
    if re.search(r"\bpolicy|warranty|guarantee|return window|eligible\b", lowered):
        return "policy_agent"
    if re.search(r"\brefund|return|cancel order|broken|damaged|defective\b", lowered):
        return "refund_specialist"
    if re.search(r"\bwhere is|track|status|delivery|delivered|order\b", lowered):
        return "order_tracker"
    return "FINISH"


def supervisor(state: AgentState) -> dict[str, Any]:
    message = _latest_message(state)
    route = "FINISH"

    prompt = (
        "Route this customer request to exactly one route. "
        "Return only a JSON object with a 'route' key.\n"
        "Valid routes: order_tracker, refund_specialist, policy_agent, FINISH.\n"
        "Examples:\n"
        "- track my order ORD-101 -> order_tracker\n"
        "- refund my broken headphones -> refund_specialist\n"
        "- what is the warranty policy -> policy_agent\n"
        "- thank you -> FINISH\n"
        f"Customer request: {message}"
    )

    try:
        response = _llm.invoke(prompt)
        content = str(response.content).strip()
        match = re.search(r"\{.*\}", content, re.DOTALL)
        parsed = json.loads(match.group(0)) if match else json.loads(content)
        candidate = str(parsed.get("route", "")).strip()
        if candidate in {"order_tracker", "refund_specialist", "policy_agent", "FINISH"}:
            route = candidate
        else:
            route = route_by_keywords(message)
    except Exception:
        route = route_by_keywords(message)

    return {"next_agent": route}

