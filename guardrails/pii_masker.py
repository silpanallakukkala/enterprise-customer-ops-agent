import re
from typing import Iterable


PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+91[-\s]?|91[-\s]?|0)?[6-9]\d{9}(?!\w)",
)
EMAIL_PATTERN = re.compile(
    r"(?<![\w.-])[A-Za-z0-9.!$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w.-])",
)
CREDIT_CARD_PATTERN = re.compile(r"(?<!\d)(?:\d[ -]*){12,18}\d(?!\d)")


def _mask_credit_cards(text: str) -> str:
    def replace(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        if 13 <= len(digits) <= 19:
            return "<CREDIT_CARD>"
        return match.group(0)

    return CREDIT_CARD_PATTERN.sub(replace, text)


def mask_pii(text: str) -> str:
    """Redact PII before a user message reaches the LLM or routing layer."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    masked = PHONE_PATTERN.sub("<PHONE_NUMBER>", text)
    masked = EMAIL_PATTERN.sub("<EMAIL_ADDRESS>", masked)
    masked = _mask_credit_cards(masked)
    return masked

