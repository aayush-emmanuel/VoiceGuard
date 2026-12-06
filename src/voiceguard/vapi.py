"""Optional Vapi end-of-call webhook adapter (Phase 08).

Maps untrusted provider webhook payloads into canonical Call objects.
Never trusts spoken text, client flags, or provider metadata as financial
authentication or authorization. Missing scope/metadata stays None/incomplete.
"""
from datetime import datetime, timezone
import hmac
from typing import Any
from .contracts import Call, ContractError, read_json

SUPPORTED_EVENT_TYPE = "end-of-call-report"
INCOMPLETE_REASONS = {
    "pipeline-error",
    "assistant-error",
    "silence-timed-out",
    "max-duration-reached",
    "customer-did-not-answer",
    "voicemail",
}


class WebhookAuthError(PermissionError):
    pass


class UnsupportedWebhookEvent(ValueError):
    pass


def verify_vapi_secret(provided: str, expected: str) -> None:
    """Verify server-configured Vapi secret using constant-time comparison."""
    if not expected:
        raise WebhookAuthError("Vapi webhook secret is not configured")
    if not provided or not hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8")):
        raise WebhookAuthError("Invalid Vapi webhook secret")


def _iso_utc(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None or dt.utcoffset() is None:
        return None
    return dt.astimezone(timezone.utc).isoformat()


def _map_speaker(role: Any) -> str:
    if not isinstance(role, str):
        return "unknown"
    low = role.strip().lower()
    if low in {"assistant", "bot", "agent"}:
        return "agent"
    if low in {"user", "customer"}:
        return "customer"
    return "unknown"


def parse_vapi_webhook(raw_body: str) -> tuple[Call, dict[str, Any]]:
    """Parse a Vapi server-URL JSON body into a canonical Call.

    Returns (Call, metadata) where metadata records the non-authoritative
    provider call status and endedReason for transparency.
    """
    payload = read_json(raw_body)
    if not isinstance(payload, dict):
        raise ContractError("Webhook body must be a JSON object")
    message = payload.get("message")
    if not isinstance(message, dict):
        raise ContractError("Missing message object in Vapi payload")
    msg_type = message.get("type")
    if msg_type != SUPPORTED_EVENT_TYPE:
        raise UnsupportedWebhookEvent(f"Unsupported Vapi message type: {msg_type}")

    call_meta = message.get("call") or {}
    if not isinstance(call_meta, dict):
        raise ContractError("Invalid call object in Vapi message")
    call_id = call_meta.get("id")
    if not isinstance(call_id, str) or not call_id.strip():
        raise ContractError("Missing Vapi call.id")

    artifact = message.get("artifact") or {}
    if not isinstance(artifact, dict):
        raise ContractError("Invalid artifact object in Vapi message")
    messages = artifact.get("messages")
    if messages is None:
        messages = message.get("messages") or []
    if not isinstance(messages, list):
        raise ContractError("Invalid Vapi messages array")

    events: list[dict[str, Any]] = []
    seq = 1
    for item in messages:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        # Skip system prompts or non-speech tool traces; never treat them as customer/agent speech.
        if role == "system":
            continue
        text = item.get("message") if "message" in item else item.get("content")
        if not isinstance(text, str) or not text.strip():
            continue
        events.append({
            "event_id": f"vapi-{seq}",
            "sequence": seq,
            "type": "speech",
            "speaker": _map_speaker(role),
            "text": text[:16000],
        })
        seq += 1

    ended_reason = message.get("endedReason")
    has_unknown_speaker = any(e["speaker"] == "unknown" for e in events)
    transcript_complete = (
        bool(events)
        and not has_unknown_speaker
        and (ended_reason not in INCOMPLETE_REASONS)
        and bool(artifact.get("transcript", True))
    )

    started_at = _iso_utc(message.get("startedAt") or call_meta.get("startedAt"))
    ended_at = _iso_utc(message.get("endedAt") or call_meta.get("endedAt"))

    canonical_call: dict[str, Any] = {
        "schema_version": "1.0",
        "source": "vapi-webhook",
        "call_id": call_id[:128],
        "revision": 1,
        "language": "en",
        "transcript_complete": transcript_complete,
        "events": events,
    }
    if started_at:
        canonical_call["started_at"] = started_at
    if ended_at and (not started_at or ended_at >= started_at):
        canonical_call["ended_at"] = ended_at

    # Never fabricate jurisdiction, entity_type, loan_type, purpose, direction, or account/customer IDs.
    return Call.from_dict(canonical_call), {
        "provider": "vapi",
        "message_type": msg_type,
        "ended_reason": ended_reason,
        "simulation_note": "Untrusted provider transcript mapped without authoritative financial context.",
    }
