"""Honest scaffold readiness output; never returns a safety approval."""

from .config import Settings


def scaffold_status(settings: Settings) -> dict:
    return {
        "phase": "00",
        "mode": settings.mode,
        "processing_status": "NOT_IMPLEMENTED",
        "safety_status": "NOT_EVALUATED",
        "external_requests": 0,
        "message": "Scaffold ready. Policy evaluation is not implemented.",
    }

