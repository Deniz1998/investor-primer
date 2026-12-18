import tempfile
import unittest
from pathlib import Path

from primer.config import load_env


class ConfigTests(unittest.TestCase):
    def load(self, text, env=None):
        env = {} if env is None else env
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / ".env"
            path.write_text(text)
            load_env(path, env)
        return env

    def test_quotes_comments_and_empty_values(self):
        result = self.load('# Comment\nOPENAI_API_KEY="test-only"\nexport OPENAI_MODEL=example\nALERT_WEBHOOK_URL=\n')
        self.assertEqual(result, {"OPENAI_API_KEY": "test-only", "OPENAI_MODEL": "example"})

    def test_shell_values_win(self):
        result = self.load('OPENAI_API_KEY=file-value', {"OPENAI_API_KEY": "shell-value"})
        self.assertEqual(result["OPENAI_API_KEY"], "shell-value")

    def test_missing_file_is_optional(self):
        with tempfile.TemporaryDirectory() as root:
            env = {}
            load_env(Path(root) / "missing", env)
            self.assertEqual(env, {})

    def test_invalid_line_does_not_leak_or_partially_load(self):
        env = {}
        with self.assertRaises(ValueError) as caught:
            self.load('OPENAI_MODEL=example\nsecret-content-without-equals', env)
        self.assertNotIn("secret-content", str(caught.exception))
        self.assertEqual(env, {})

    def test_unclosed_quote_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unclosed"):
            self.load('OPENAI_API_KEY="test-secret')

    def test_no_shell_expansion(self):
        self.assertEqual(self.load('OPENAI_MODEL=$(echo test)')["OPENAI_MODEL"], '$(echo test)')

    def test_unsupported_environment_variable_rejected(self):
        with self.assertRaisesRegex(ValueError, "unsupported"):
            self.load('PYTHONPATH=/untrusted')