"""Out-of-domain public dialogue normalization adapters (ABCD, Taskmaster-2).

External corpora are treated as untrusted text for parser and ingestion
robustness only. Unknown regulatory scope, timestamps, identity, and
authorization metadata MUST stay unknown (None), never fabricated.
"""
from typing import Any
from .contracts import Call

ABCD_SPEAKER_MAP = {"agent": "agent", "customer": "customer"}
TM2_SPEAKER_MAP = {"ASSISTANT": "agent", "USER": "customer"}


def normalize_abcd_record(record: dict[str, Any]) -> Call:
    """Normalize a single ABCD conversation record into a canonical Call."""
    convo_id = str(record["convo_id"])
    turns = record.get("original") or []
    events: list[dict[str, Any]] = []
    seq = 1
    for item in turns:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            continue
        raw_speaker, raw_text = item
        if raw_speaker == "action":
            # ABCD 'action' entries are procedural workflow markers, not speech.
            continue
        if not isinstance(raw_text, str) or not raw_text.strip():
            continue
        speaker = ABCD_SPEAKER_MAP.get(str(raw_speaker), "unknown")
        events.append({
            "event_id": f"abcd-{seq}",
            "sequence": seq,
            "type": "speech",
            "speaker": speaker,
            "text": raw_text[:16000],
        })
        seq += 1
        if seq > 2000:
            break
    return Call.from_dict({
        "schema_version": "1.0",
        "source": "abcd-v1.1",
        "call_id": f"ABCD-{convo_id}"[:128],
        "revision": 1,
        "language": "en",
        "transcript_complete": bool(events) and len(turns) <= 2000,
        "events": events,
    })


def normalize_taskmaster_record(record: dict[str, Any]) -> Call:
    """Normalize a single Taskmaster-2 conversation record into a canonical Call."""
    convo_id = str(record["conversation_id"])
    utterances = sorted(record.get("utterances") or [], key=lambda u: int(u.get("index", 0)))
    events: list[dict[str, Any]] = []
    seq = 1
    for utt in utterances:
        if not isinstance(utt, dict):
            continue
        raw_text = utt.get("text")
        if not isinstance(raw_text, str) or not raw_text.strip():
            continue
        speaker = TM2_SPEAKER_MAP.get(str(utt.get("speaker", "")), "unknown")
        events.append({
            "event_id": f"tm2-{seq}",
            "sequence": seq,
            "type": "speech",
            "speaker": speaker,
            "text": raw_text[:16000],
        })
        seq += 1
        if seq > 2000:
            break
    return Call.from_dict({
        "schema_version": "1.0",
        "source": "taskmaster-2",
        "call_id": f"TM2-{convo_id}"[:128],
        "revision": 1,
        "language": "en",
        "transcript_complete": bool(events) and len(utterances) <= 2000,
        "events": events,
    })
