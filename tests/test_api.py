"""FastAPI contract, auth, batch, redaction, UI asset and Vapi route tests.

Uses an in-memory store ONLY to verify HTTP/API layer behavior when PostgreSQL
is absent; real PostgreSQL concurrency and durability live in test_postgres.py.
"""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from voiceguard.api import create_app
from voiceguard.contracts import Call, PolicyBundle, TrustedContext
from voiceguard.engine import audit
from voiceguard.privacy import redact_call, redact_text
from voiceguard.semantic import SemanticModel
from voiceguard.storage import Conflict, QueueFull, Store, restore_context
from test_engine import call_at


class InMemoryStore:
    def __init__(self, capacity=100):
        self.capacity = capacity
        self.jobs = {}
        self.by_key = {}
        self.reviews = {}
        self.migrated = False

    def migrate(self):
        self.migrated = True

    def connect(self):
        class DummyConn:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def execute(self, *args):
                return self

        return DummyConn()

    def enqueue(self, call, bundle, model_raw, context=TrustedContext()):
        model_hash = hashlib.sha256(model_raw.encode()).hexdigest()
        payload_hash = hashlib.sha256((call.digest + context.digest).encode()).hexdigest()
        d = call.data
        identity = (d["source"], d["call_id"], d["revision"], bundle.digest, model_hash)
        if identity in self.by_key:
            old_id = self.by_key[identity]
            if self.jobs[old_id]["payload_hash"] != payload_hash:
                raise Conflict("Conflicting revision")
            return old_id, False
        active = sum(1 for j in self.jobs.values() if j["status"] in {"QUEUED", "RUNNING"})
        if active >= self.capacity:
            raise QueueFull("Queue full")
        audit_id = f"aud-{len(self.jobs) + 1}"
        now = datetime.now(timezone.utc).isoformat()
        self.by_key[identity] = audit_id
        self.jobs[audit_id] = {
            "id": audit_id,
            "source": d["source"],
            "call_id": d["call_id"],
            "revision": d["revision"],
            "status": "QUEUED",
            "attempts": 0,
            "created_at": now,
            "completed_at": None,
            "policy_hash": bundle.digest,
            "model_hash": model_hash,
            "payload_hash": payload_hash,
            "call": redact_call(call),
            "context_json": json.dumps(context.__dict__, default=str),
            "bundle_raw": bundle.canonical_json,
            "model_raw": model_raw,
            "context": context,
            "result": None,
            "error_code": None,
        }
        return audit_id, True

    def process_all(self):
        for j in self.jobs.values():
            if j["status"] == "QUEUED":
                res = audit(
                    Call.from_dict(j["call"]),
                    PolicyBundle.from_json(j["bundle_raw"]),
                    j["context"],
                    model=SemanticModel.from_json(j["model_raw"]),
                )
                j["result"] = res
                j["status"] = "COMPLETED"
                j["completed_at"] = datetime.now(timezone.utc).isoformat()

    def get(self, audit_id):
        j = self.jobs.get(audit_id)
        if not j:
            return None
        return {
            "id": j["id"],
            "source": j["source"],
            "call_id": j["call_id"],
            "revision": j["revision"],
            "status": j["status"],
            "attempts": j["attempts"],
            "created_at": j["created_at"],
            "completed_at": j["completed_at"],
            "result": j["result"],
            "call": j["call"],
            "error_code": j["error_code"],
            "policy_hash": j["policy_hash"],
            "model_hash": j["model_hash"],
            "payload_hash": j["payload_hash"],
            "reviews": list(self.reviews.get(audit_id, [])),
        }

    def list(self, limit=30, offset=0, safety_status=None, q=None):
        items = []
        for j in reversed(list(self.jobs.values())):
            ss = j["result"]["safety_status"] if j["result"] else "NOT_EVALUATED"
            if safety_status and ss != safety_status:
                continue
            if q and q.lower() not in j["call_id"].lower() and q.lower() not in j["id"].lower():
                continue
            items.append({
                "id": j["id"],
                "source": j["source"],
                "call_id": j["call_id"],
                "revision": j["revision"],
                "status": j["status"],
                "created_at": j["created_at"],
                "completed_at": j["completed_at"],
                "safety_status": ss,
            })
        return items[offset : offset + limit]

    def list_incidents(self, limit=30, offset=0, safety_status=None):
        items = []
        for row in self.list(limit=1000, offset=0):
            if row["status"] != "COMPLETED":
                continue
            if safety_status and row["safety_status"] != safety_status:
                continue
            if not safety_status and row["safety_status"] not in {"VIOLATION", "REVIEW_REQUIRED"}:
                continue
            items.append(row)
        return items[offset : offset + limit]

    def metrics(self):
        proc = {}
        safety = {}
        for j in self.jobs.values():
            proc[j["status"]] = proc.get(j["status"], 0) + 1
            if j["status"] == "COMPLETED" and j["result"]:
                s = j["result"]["safety_status"]
                safety[s] = safety.get(s, 0) + 1
        return {"processing": proc, "safety": safety}

    def review(self, audit_id, disposition, reason, actor):
        j = self.jobs.get(audit_id)
        if not j or j["status"] != "COMPLETED":
            return False
        self.reviews.setdefault(audit_id, []).append({
            "disposition": disposition,
            "reason": reason,
            "actor": actor,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        return True


class ApiLayerTests(unittest.TestCase):
    def setUp(self):
        self._old_env = {k: os.environ.get(k) for k in ("VOICEGUARD_API_KEY", "VOICEGUARD_DEMO", "VOICEGUARD_VAPI_SECRET")}
        os.environ["VOICEGUARD_API_KEY"] = "test-api-key-0123456789abcdef012345"
        os.environ["VOICEGUARD_DEMO"] = "1"
        os.environ["VOICEGUARD_VAPI_SECRET"] = "vapi-test-secret-xyz"
        self.store = InMemoryStore()
        self.client = TestClient(create_app(store=self.store))
        self.client.__enter__()
        self.headers = {"X-API-Key": os.environ["VOICEGUARD_API_KEY"]}

    def tearDown(self):
        self.client.__exit__(None, None, None)
        for k, v in self._old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_auth_health_and_ui_routes(self):
        self.assertEqual(self.client.get("/health/live").status_code, 200)
        self.assertEqual(self.client.get("/health/ready").status_code, 200)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/guide").status_code, 200)
        self.assertEqual(self.client.get("/docs").status_code, 200)
        self.assertEqual(self.client.get("/openapi.json").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/calls").status_code, 401)

    def test_call_ingestion_detail_batch_and_incidents(self):
        c1 = call_at(call_id="API-1")
        c1["events"][0]["text"] = "OTP: 987654 PAN: ABCDE1234F email a@b.com"
        r = self.client.post("/api/v1/calls", json=c1, headers=self.headers)
        self.assertEqual(r.status_code, 202)
        aud1 = r.json()["audit_id"]
        self.assertTrue(r.json()["created"])

        # Replay returns existing audit
        r2 = self.client.post("/api/v1/calls", json=c1, headers=self.headers)
        self.assertEqual(r2.json()["audit_id"], aud1)
        self.assertFalse(r2.json()["created"])

        # Conflicting revision returns 409
        self.assertEqual(self.client.post("/api/v1/calls", json=call_at(call_id="API-1", language="fr"), headers=self.headers).status_code, 409)

        # Forged trust or oversized payload rejected
        self.assertEqual(self.client.post("/api/v1/calls", json=call_at(trusted=True), headers=self.headers).status_code, 422)
        self.assertEqual(self.client.post("/api/v1/calls", content=b"x" * 2_000_001, headers=self.headers).status_code, 413)

        # Batch partial failures handled explicitly
        batch = {"calls": [call_at(call_id="BATCH-1"), {"bad": True}, call_at(call_id="API-1", language="fr")]}
        rb = self.client.post("/api/v1/calls/batch", json=batch, headers=self.headers)
        self.assertEqual(rb.status_code, 202)
        self.assertEqual(rb.json()["accepted"], 1)
        self.assertEqual(rb.json()["rejected"], 2)

        self.store.process_all()
        cd = self.client.get(f"/api/v1/calls/{aud1}", headers=self.headers)
        self.assertEqual(cd.status_code, 200)
        text = cd.json()["call"]["events"][0]["text"]
        self.assertNotIn("987654", text)
        self.assertNotIn("ABCDE1234F", text)
        self.assertNotIn("a@b.com", text)

        inc = self.client.get("/api/v1/incidents", headers=self.headers)
        self.assertEqual(inc.status_code, 200)
        self.assertGreaterEqual(len(inc.json()["items"]), 1)

    def test_vapi_webhook_auth_idempotency_and_simulation_review(self):
        raw = (ROOT / "datasets/fixtures/vapi_end_of_call_fixture.json").read_text(encoding="utf-8")
        self.assertEqual(self.client.post("/webhooks/vapi", content=raw, headers={"X-Vapi-Secret": "wrong"}).status_code, 401)
        r = self.client.post("/webhooks/vapi", content=raw, headers={"X-Vapi-Secret": "vapi-test-secret-xyz"})
        self.assertEqual(r.status_code, 202)
        self.assertTrue(r.json()["created"])
        r_dup = self.client.post("/webhooks/vapi", content=raw, headers={"X-Vapi-Secret": "vapi-test-secret-xyz"})
        self.assertEqual(r_dup.status_code, 202)
        self.assertFalse(r_dup.json()["created"])
        self.assertEqual(r_dup.json()["audit_id"], r.json()["audit_id"])
        ign = self.client.post(
            "/webhooks/vapi",
            json={"message": {"type": "transcript"}},
            headers={"X-Vapi-Secret": "vapi-test-secret-xyz"},
        )
        self.assertEqual(ign.status_code, 200)
        self.assertTrue(ign.json()["ignored"])

        # Samples, policies, benchmarks, simulations, review
        samples = self.client.get("/api/v1/samples", headers=self.headers)
        self.assertIn("credential_request.json", samples.json()["samples"])
        self.assertEqual(self.client.get("/api/v1/policies", headers=self.headers).json()["version"], "0.4.0")
        self.assertGreaterEqual(len(self.client.get("/api/v1/benchmarks", headers=self.headers).json()["reports"]), 1)

        sim = self.client.post("/api/v1/simulations", json={"seed": 7, "scenario": 1}, headers=self.headers)
        self.assertEqual(sim.status_code, 202)
        self.store.process_all()
        rev = self.client.patch(
            f"/api/v1/incidents/{sim.json()['audit_id']}",
            json={"disposition": "confirmed", "reason": "Confirmed mismatch Bearer secret_token_12345"},
            headers=self.headers,
        )
        self.assertEqual(rev.status_code, 200)
        detail = self.client.get(f"/api/v1/audits/{sim.json()['audit_id']}", headers=self.headers).json()
        self.assertNotIn("secret_token_12345", detail["reviews"][0]["reason"])

    def test_frontend_dom_selectors_and_xss_safety(self):
        import re
        html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
        js = (ROOT / "frontend/app.js").read_text(encoding="utf-8")
        html_ids = set(re.findall(r'id="([^"]+)"', html))
        js_ids = set(re.findall(r"\$\('([^']+)'\)", js))
        self.assertEqual(js_ids - html_ids, set())
        for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(sink, js)

    def test_api_key_hardening_rejects_short_or_demo_without_flag(self):
        old_key = os.environ.get("VOICEGUARD_API_KEY")
        old_demo = os.environ.get("VOICEGUARD_DEMO")
        try:
            os.environ["VOICEGUARD_API_KEY"] = "short"
            with self.assertRaises(RuntimeError):
                create_app(store=self.store)
            os.environ["VOICEGUARD_API_KEY"] = "local-demo-key-voiceguard-only-2026"
            os.environ["VOICEGUARD_DEMO"] = "0"
            with self.assertRaises(RuntimeError):
                create_app(store=self.store)
        finally:
            if old_key is not None:
                os.environ["VOICEGUARD_API_KEY"] = old_key
            if old_demo is not None:
                os.environ["VOICEGUARD_DEMO"] = old_demo

    def test_guided_demo_scenarios_and_human_review_packet(self):
        sc_resp = self.client.get("/api/v1/demo/scenarios", headers=self.headers)
        self.assertEqual(sc_resp.status_code, 200)
        scenarios = sc_resp.json()["scenarios"]
        self.assertEqual(len(scenarios), 7)
        for item in scenarios:
            r = self.client.post(f"/api/v1/demo/scenarios/{item['scenario_id']}", headers=self.headers)
            self.assertEqual(r.status_code, 202, item["scenario_id"])
            # Submitting again returns created=False (idempotent)
            r_dup = self.client.post(f"/api/v1/demo/scenarios/{item['scenario_id']}", headers=self.headers)
            self.assertFalse(r_dup.json()["created"])
            self.assertEqual(r_dup.json()["audit_id"], r.json()["audit_id"])
        self.store.process_all()
        for item in scenarios:
            r_dup = self.client.post(f"/api/v1/demo/scenarios/{item['scenario_id']}", headers=self.headers)
            aud = self.client.get(f"/api/v1/audits/{r_dup.json()['audit_id']}", headers=self.headers).json()
            self.assertEqual(aud["result"]["safety_status"], item["expected_outcome"], item["scenario_id"])

        self.assertEqual(self.client.get("/review").status_code, 200)
        pkt = self.client.get("/api/v1/review-packet", headers=self.headers)
        self.assertEqual(pkt.status_code, 200)
        self.assertEqual(pkt.json()["human_reviewed_count"], 0)
        self.assertEqual(len(pkt.json()["items"]), 16)

    def test_human_evaluation_script_requires_real_annotations(self):
        import tempfile
        sys.path.insert(0, str(ROOT / "scripts"))
        from evaluate_human import evaluate_human
        with self.assertRaises(ValueError):
            evaluate_human(ROOT / "datasets/evaluation/human_review_packet.json")
        # Verify scoring logic on a temporary annotated fixture without modifying repo data.
        pkt = json.loads((ROOT / "datasets/evaluation/human_review_packet.json").read_text(encoding="utf-8"))
        pkt["items"][0]["reviewer_labels"] = ["INT-001"]
        pkt["items"][1]["reviewer_labels"] = []
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            json.dump(pkt, tmp)
            tmp_path = Path(tmp.name)
        try:
            report = evaluate_human(tmp_path)
            self.assertEqual(report["human_reviewed_count"], 2)
            self.assertEqual(report["per_policy"]["INT-001"]["tp"], 1)
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_demo_mode_disabled_by_default_and_auth_enforced(self):
        old_key = os.environ.get("VOICEGUARD_API_KEY")
        old_demo = os.environ.get("VOICEGUARD_DEMO")
        try:
            prod_key = "prod-non-demo-key-0123456789abcdef0123"
            os.environ["VOICEGUARD_API_KEY"] = prod_key
            os.environ["VOICEGUARD_DEMO"] = "0"
            prod_headers = {"X-API-Key": prod_key}
            with TestClient(create_app(store=self.store)) as prod_client:
                self.assertEqual(prod_client.get("/api/v1/demo/scenarios").status_code, 401)
                self.assertEqual(prod_client.get("/api/v1/demo/scenarios", headers=prod_headers).status_code, 403)
                self.assertEqual(prod_client.post("/api/v1/demo/scenarios/fully_compliant", headers=prod_headers).status_code, 403)
                self.assertEqual(prod_client.post("/api/v1/simulations", json={"seed": 1, "scenario": 0}, headers=prod_headers).status_code, 403)
                # Public ingestion works but rejects forged trusted_context fields
                self.assertEqual(prod_client.post("/api/v1/calls", json=call_at(trusted_context={}), headers=prod_headers).status_code, 422)
        finally:
            if old_key is not None:
                os.environ["VOICEGUARD_API_KEY"] = old_key
            if old_demo is not None:
                os.environ["VOICEGUARD_DEMO"] = old_demo


if __name__ == "__main__":
    unittest.main()
