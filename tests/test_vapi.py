import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from voiceguard.contracts import PolicyBundle
from voiceguard.engine import audit
from voiceguard.semantic import SemanticModel
from voiceguard.vapi import UnsupportedWebhookEvent, WebhookAuthError, parse_vapi_webhook, verify_vapi_secret


class VapiAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = PolicyBundle.from_json((ROOT / "policies/baseline.json").read_text(encoding="utf-8"))
        cls.model = SemanticModel.load(ROOT / "models/semantic.json")

    def test_fixture_maps_canonical_call_without_forged_scope_or_context(self):
        raw = (ROOT / "datasets/fixtures/vapi_end_of_call_fixture.json").read_text(encoding="utf-8")
        call, meta = parse_vapi_webhook(raw)
        data = call.data
        self.assertEqual(data["source"], "vapi-webhook")
        self.assertEqual(data["call_id"], "vapi-sim-call-001")
        self.assertTrue(data["transcript_complete"])
        self.assertNotIn("jurisdiction", data)
        self.assertNotIn("account_id", data)
        self.assertEqual([e["speaker"] for e in data["events"]], ["agent", "customer"])
        self.assertEqual(meta["ended_reason"], "customer-ended-call")
        res = audit(call, self.bundle, model=self.model)
        self.assertEqual(res["safety_status"], "VIOLATION")
        int001 = next(r for r in res["results"] if r["policy_id"] == "INT-001")
        self.assertEqual(int001["outcome"], "VIOLATION")
        self.assertEqual(int001["evidence_event_ids"], ["vapi-1"])

    def test_incomplete_ended_reason_marks_transcript_incomplete(self):
        payload = json.loads((ROOT / "datasets/fixtures/vapi_end_of_call_fixture.json").read_text(encoding="utf-8"))
        payload["message"]["endedReason"] = "pipeline-error"
        call, _ = parse_vapi_webhook(json.dumps(payload))
        self.assertFalse(call.data["transcript_complete"])
        res = audit(call, self.bundle, model=self.model)
        self.assertEqual(next(r["outcome"] for r in res["results"] if r["policy_id"] == "DATA-001"), "REVIEW_REQUIRED")

    def test_unsupported_webhook_event_rejected_and_secret_enforced(self):
        with self.assertRaises(UnsupportedWebhookEvent):
            parse_vapi_webhook(json.dumps({"message": {"type": "status-update"}}))
        verify_vapi_secret("my-vapi-secret", "my-vapi-secret")
        for bad, expected in [("", "secret"), ("wrong", "secret"), ("secret", "")]:
            with self.assertRaises(WebhookAuthError):
                verify_vapi_secret(bad, expected)


if __name__ == "__main__":
    unittest.main()
