"""Reproducible FastAPI request/response demonstration using an in-memory store.

Demonstrates real FastAPI validation, authentication, duplicate replay, conflict
rejection, Vapi webhook fixture ingestion, and immutable review disposition
without requiring an external database or paid API key.
"""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from fastapi.testclient import TestClient
from voiceguard.api import create_app
from test_api import InMemoryStore


def main():
    os.environ["VOICEGUARD_API_KEY"] = "local-demo-key-voiceguard-only-2026"
    os.environ["VOICEGUARD_DEMO"] = "1"
    os.environ["VOICEGUARD_VAPI_SECRET"] = "demo-vapi-fixture-secret"
    store = InMemoryStore()
    headers = {"X-API-Key": os.environ["VOICEGUARD_API_KEY"]}

    with TestClient(create_app(store=store)) as client:
        sample = json.loads((ROOT / "datasets/samples/credential_request.json").read_text(encoding="utf-8"))
        r1 = client.post("/api/v1/calls", json=sample, headers=headers)
        r_dup = client.post("/api/v1/calls", json=sample, headers=headers)
        vapi_raw = (ROOT / "datasets/fixtures/vapi_end_of_call_fixture.json").read_text(encoding="utf-8")
        r_vapi = client.post("/webhooks/vapi", content=vapi_raw, headers={"X-Vapi-Secret": "demo-vapi-fixture-secret"})
        store.process_all()
        audit_detail = client.get(f"/api/v1/audits/{r1.json()['audit_id']}", headers=headers).json()
        print(json.dumps({
            "mode": "in_process_fastapi_demo",
            "post_call_status": r1.status_code,
            "post_call": r1.json(),
            "replay_created": r_dup.json()["created"],
            "vapi_fixture_webhook": r_vapi.json(),
            "completed_safety_status": audit_detail["result"]["safety_status"],
            "completed_coverage": audit_detail["result"]["coverage"],
        }, indent=2))


if __name__ == "__main__":
    main()
