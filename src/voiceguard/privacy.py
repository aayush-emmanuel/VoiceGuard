"""Targeted display/persistence redaction preserving dates and financial amounts.

Redacts emails, DB URIs, Bearer/API tokens, credential key-value pairs,
Indian PAN, Aadhaar-length numbers, and payment card sequences without
destroying ISO dates or loan balances needed for audit traceability.
"""
import re


def redact_text(value: str) -> str:
    value = re.sub(r"(?i)\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b", "[EMAIL]", value)
    value = re.sub(r"(?i)\bpostgres(?:ql)?://\S+", "[DB_URI]", value)
    value = re.sub(r"(?i)\bBearer\s+[A-Za-z0-9._-]{6,}", "Bearer [REDACTED]", value)
    value = re.sub(r"\b(?:sk_live|sk_test|pk_live|tok|ghp|AIza)[A-Za-z0-9_-]{6,}\b", "[SECRET_TOKEN]", value)
    value = re.sub(
        r"(?i)\b(password|passcode|pin|mpin|otp|cvv|secret|token|api_key)\s*[:=]\s*\S+",
        r"\1=[REDACTED]",
        value,
    )
    value = re.sub(
        r"(?i)\b(password|passcode|pin|mpin|otp|cvv)\s+(?:is\s+)?(\d{3,8})\b",
        r"\1 [REDACTED]",
        value,
    )
    value = re.sub(r"\b[A-Z]{5}\d{4}[A-Z]\b", "[PAN]", value)
    value = re.sub(r"\b\d{4}[\s-]\d{4}[\s-]\d{4}\b", "[AADHAAR]", value)
    value = re.sub(r"\b(?:\d{4}[\s-]?){3}\d{1,4}\b", "[CARD]", value)
    return value


def redact_call(call):
    data = call.data
    for event in data["events"]:
        if event["type"] == "speech":
            event["text"] = redact_text(event["text"])
    return data
