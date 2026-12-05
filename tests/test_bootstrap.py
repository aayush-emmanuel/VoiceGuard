import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from voiceguard.bootstrap import scaffold_status
from voiceguard.config import Settings


class CostBoundaryTests(unittest.TestCase):
    def test_default_has_no_external_budget(self):
        settings = Settings.from_env({})
        self.assertEqual(settings.external_request_limit, 0)
        self.assertEqual(settings.external_token_limit, 0)

    def test_nonzero_budgets_rejected(self):
        for key, value in itertools.product(
            ["VOICEGUARD_EXTERNAL_REQUEST_LIMIT", "VOICEGUARD_EXTERNAL_TOKEN_LIMIT"],
            ["-1", "1", "100000", "0.5", "invalid"],
        ):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                Settings.from_env({key: value})

    def test_external_mode_rejected_even_with_key(self):
        with self.assertRaises(ValueError):
            Settings.from_env({"VOICEGUARD_MODE": "gemini", "GEMINI_API_KEY": "test-only"})

    def test_direct_constructor_cannot_bypass_budget(self):
        for value in (True, 1, -1, "0", 0.0):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Settings(external_request_limit=value)

    def test_scaffold_never_claims_audit_or_pass(self):
        result = scaffold_status(Settings())
        self.assertEqual(result["safety_status"], "NOT_EVALUATED")
        self.assertEqual(result["processing_status"], "NOT_IMPLEMENTED")

    def test_smoke_from_different_directory(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("VOICEGUARD_")}
        result = subprocess.run([sys.executable, str(ROOT / "scripts/smoke.py")],
                                cwd=ROOT.parent, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["sample_files_read"], 3)
        self.assertEqual(data["safety_status"], "NOT_EVALUATED")

    def test_cli_rejects_paid_mode_without_echoing_key(self):
        env = dict(os.environ, VOICEGUARD_MODE="gemini", GEMINI_API_KEY="secret-test-value")
        result = subprocess.run([sys.executable, str(ROOT / "scripts/smoke.py")],
                                env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("secret-test-value", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()

