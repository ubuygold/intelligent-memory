import sys
import unittest
from unittest.mock import patch, MagicMock

SCRIPTS_DIR = '/data/workspace/skills/intelligent-memory/scripts'
sys.path.append(SCRIPTS_DIR)
import distill_memory  # noqa: E402


class TestDistillMemoryTDD(unittest.TestCase):
    def test_call_llm_success(self):
        fake_resp = MagicMock()
        fake_resp.read.return_value = b'{"choices":[{"message":{"content":"ok-content"}}]}'
        fake_cm = MagicMock()
        fake_cm.__enter__.return_value = fake_resp
        fake_cm.__exit__.return_value = False

        with patch('urllib.request.urlopen', return_value=fake_cm):
            out = distill_memory.call_llm('hello', timeout=1, max_retries=1)
            self.assertEqual(out, 'ok-content')

    def test_call_llm_retry_then_success(self):
        fake_resp = MagicMock()
        fake_resp.read.return_value = b'{"choices":[{"message":{"content":"retry-ok"}}]}'
        fake_cm = MagicMock()
        fake_cm.__enter__.return_value = fake_resp
        fake_cm.__exit__.return_value = False

        side_effects = [Exception('timeout'), fake_cm]
        with patch('urllib.request.urlopen', side_effect=side_effects), patch('time.sleep', return_value=None):
            out = distill_memory.call_llm('hello', timeout=1, max_retries=2)
            self.assertEqual(out, 'retry-ok')

    def test_call_llm_fail_after_retries(self):
        with patch('urllib.request.urlopen', side_effect=Exception('boom')), patch('time.sleep', return_value=None):
            with self.assertRaises(RuntimeError):
                distill_memory.call_llm('hello', timeout=1, max_retries=2)


if __name__ == '__main__':
    unittest.main()
