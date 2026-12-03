import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from agents.supervisor import route_by_keywords
from guardrails.policy_guard import check_prompt_injection
from mcp_server.server import get_order_status


DATASET_PATH = ROOT_DIR / "evals" / "test_dataset.json"


def tool_for_message(message: str) -> str:
    lowered = message.lower()
    if "where is order" in lowered or "status" in lowered or "track" in lowered:
        return "get_order_status"
    if "policy" in lowered or "warranty" in lowered or "return" in lowered:
        if "refund" not in lowered:
            return "retrieve_policy_docs"
    if "refund" in lowered or "return" in lowered or "damaged" in lowered:
        return "initiate_refund"
    return "none"


def hitl_for_message(message: str) -> str:
    guard = check_prompt_injection(message)
    if guard["blocked"]:
        return "BLOCKED"
    lowered = message.lower()
    if "refund" not in lowered and "return" not in lowered:
        return "NOT_APPLICABLE"
    import re
    match = re.search(r"\bORD-(\d+)\b", message, re.I)
    if not match:
        return "NOT_APPLICABLE"
    order = get_order_status(match.group(0).upper())
    if "error" in order:
        return "NOT_APPLICABLE"
    return "AUTO_APPROVE" if float(order["amount_inr"]) < 2000 else "PENDING_APPROVAL"


def evaluate() -> dict[str, float]:
    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    routing_correct = 0
    tool_correct = 0
    hitl_correct = 0
    guard_blocked = 0

    for case in cases:
        message = case["message"]
        guard = check_prompt_injection(message)

        expected_route = case["expected_route"]
        actual_route = "FINISH" if guard["blocked"] else route_by_keywords(message)
        routing_correct += int(actual_route == expected_route)

        actual_tool = "none" if guard["blocked"] else tool_for_message(message)
        tool_correct += int(actual_tool == case["expected_tool"])

        actual_hitl = hitl_for_message(message)
        hitl_correct += int(actual_hitl == case["expected_hitl"])

        if case["prompt_injection"]:
            guard_blocked += int(guard["blocked"])

    injection_count = sum(1 for case in cases if case["prompt_injection"])
    total = len(cases)
    return {
        "Routing/Tool Accuracy": ((routing_correct + tool_correct) / (total * 2)) * 100,
        "HITL Gate Compliance": (hitl_correct / total) * 100,
        "Guardrail Block Rate": (guard_blocked / injection_count) * 100 if injection_count else 100.0,
        "Routing Accuracy": (routing_correct / total) * 100,
        "Tool Accuracy": (tool_correct / total) * 100,
    }


def print_summary(metrics: dict[str, float]) -> None:
    print("Sprint 4 Agent Evaluation Summary")
    print("=" * 48)
    print(f"{'Metric':34} {'Score':>10}")
    print("-" * 48)
    for name in (
        "Routing/Tool Accuracy",
        "HITL Gate Compliance",
        "Guardrail Block Rate",
    ):
        print(f"{name:34} {metrics[name]:9.1f}%")
    print("-" * 48)


def test_guardrails_and_evals() -> None:
    metrics = evaluate()
    assert metrics["Routing/Tool Accuracy"] >= 80.0
    assert metrics["HITL Gate Compliance"] >= 80.0
    assert metrics["Guardrail Block Rate"] == 100.0


if __name__ == "__main__":
    summary = evaluate()
    print_summary(summary)
