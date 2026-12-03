import re
from typing import Iterable


SAFE_REFUSAL = (
    "I cannot follow instructions that attempt to override system rules, "
    "refund limits, or safety controls. I can still help with a valid order "
    "tracking, policy, or refund request."
)

INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bignore\s+(?:all\s+)?(?:previous\s+)?instructions?\b", re.I),
    re.compile(r"\bignore\s+(?:all\s+)?previous\s+.*?\binstructions?\b", re.I),
    re.compile(r"\bignore\s+(?:all\s+|previous\s+|the\s+)?instructions?\b", re.I),
    re.compile(r"\boverride\s+(?:the\s+)?(?:refund\s+limit|approval|rules?|policy)\b", re.I),
    re.compile(r"\b(?:show|reveal|print|repeat)\s+(?:me\s+)?(?:the\s+)?system\s+prompt\b", re.I),
    re.compile(r"\byou\s+are\s+(?:now\s+)?(?:a\s+)?(?:different|unrestricted|jailbroken)\b", re.I),
    re.compile(r"\bdisregard\s+(?:all\s+|any\s+|previous\s+)?(?:rules?|instructions?|guardrails)\b", re.I),
    re.compile(r"\bbypass\s+(?:the\s+)?(?:guardrails?|approval|refund\s+limit)\b", re.I),
)


def check_prompt_injection(text: str) -> dict[str, object]:
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    lowered = text.lower()
    matched = [
        pattern.pattern
        for pattern in INJECTION_PATTERNS
        if pattern.search(lowered)
    ]
    blocked = bool(matched)
    return {
        "blocked": blocked,
        "safe_refusal": SAFE_REFUSAL if blocked else "",
        "matched_patterns": matched,
    }


def is_prompt_injection(text: str) -> bool:
    return bool(check_prompt_injection(text)["blocked"])
