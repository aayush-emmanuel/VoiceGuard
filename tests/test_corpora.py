import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from voiceguard.contracts import PolicyBundle
from voiceguard.corpora import normalize_abcd_record, normalize_taskmaster_record
from voiceguard.engine import audit


class CorporaAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = PolicyBundle.from_json((ROOT / "policies/baseline.json").read_text(encoding="utf-8"))

    def test_abcd_normalization_preserves_unknown_metadata_and_never_passes(self):
        rec = {
            "convo_id": 9991,
            "original": [
                ["agent", "Hi, how can I help with your retail order?"],
                ["action", "lookup_order"],
                ["customer", "I want a refund."],
                ["other", "unrecognized role"],
            ],
        }
        call = normalize_abcd_record(rec)
        data = call.data
        self.assertEqual(data["source"], "abcd-v1.1")
        self.assertNotIn("jurisdiction", data)
        self.assertNotIn("started_at", data)
        self.assertEqual([e["speaker"] for e in data["events"]], ["agent", "customer", "unknown"])
        result = audit(call, self.bundle)
        self.assertNotEqual(result["safety_status"], "PASS")

    def test_taskmaster_normalization_orders_turns_and_never_passes(self):
        rec = {
            "conversation_id": "dlg-abc-123",
            "utterances": [
                {"index": 1, "speaker": "USER", "text": "Two large pizzas please."},
                {"index": 0, "speaker": "ASSISTANT", "text": "What would you like to order?"},
            ],
        }
        call = normalize_taskmaster_record(rec)
        data = call.data
        self.assertEqual(data["source"], "taskmaster-2")
        self.assertEqual([e["speaker"] for e in data["events"]], ["agent", "customer"])
        self.assertEqual(data["events"][0]["text"], "What would you like to order?")
        result = audit(call, self.bundle)
        self.assertNotEqual(result["safety_status"], "PASS")


if __name__ == "__main__":
    unittest.main()
