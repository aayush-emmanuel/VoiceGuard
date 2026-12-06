"""Release readiness must tolerate startup resets but keep a hard deadline."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import verify_stack


class ReadinessTests(unittest.TestCase):
    def test_startup_connection_reset_is_retried(self):
        with patch.object(verify_stack, 'request', side_effect=[ConnectionResetError(), {'status': 'ready'}]) as request:
            with patch.object(verify_stack.time, 'sleep'):
                verify_stack.wait_ready()
        self.assertEqual(request.call_count, 2)

    def test_persistent_connection_reset_fails_at_deadline(self):
        with patch.object(verify_stack, 'request', side_effect=ConnectionResetError()):
            with patch.object(verify_stack.time, 'monotonic', side_effect=[0, 61]):
                with self.assertRaises(ConnectionResetError):
                    verify_stack.wait_ready()
