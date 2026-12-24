import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app.main as main_module


class _FakeMessage:
    content = "ok"
    tool_calls = None


class _FakeChoice:
    message = _FakeMessage()
    finish_reason = "stop"


class _FakeResponse:
    choices = [_FakeChoice()]


class _FakeCompletions:
    requests: list[list[dict[str, str]]] = []

    def create(self, **kwargs):
        _FakeCompletions.requests.append(list(kwargs["messages"]))
        return _FakeResponse()


class _FakeChat:
    def __init__(self):
        self.completions = _FakeCompletions()


class _FakeOpenAI:
    def __init__(self, **kwargs):
        self.chat = _FakeChat()


class MainIntegrationTests(unittest.TestCase):
    def setUp(self):
        self._original_cwd = os.getcwd()
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._cleanup)
        root = Path(self._temp.name)
        skill_dir = root / ".claude" / "skills" / "apple"
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text(
            "---\nname: apple\ndescription: Apple skill.\n---\n\n"
            "APPLE_BODY_SENTINEL\n",
            encoding="utf-8",
        )
        os.chdir(root)

    def _cleanup(self):
        os.chdir(self._original_cwd)
        self._temp.cleanup()

    def run_prompt(self, prompt: str) -> list[dict[str, str]]:
        _FakeCompletions.requests.clear()
        with patch.object(main_module, "OpenAI", _FakeOpenAI), patch.object(
            main_module, "API_KEY", "test-key"
        ), patch.object(sys, "argv", ["prog", "-p", prompt]):
            main_module.main()
        return list(_FakeCompletions.requests[0])

    def test_normal_prompt_does_not_include_skill_body(self) -> None:
        messages = self.run_prompt("what is the deploy target?")
        rendered = "\n".join(message["content"] for message in messages)
        self.assertNotIn("APPLE_BODY_SENTINEL", rendered)
        self.assertIn("Apple skill.", rendered)

    def test_slash_prompt_loads_skill_body(self) -> None:
        messages = self.run_prompt("/apple")
        rendered = "\n".join(message["content"] for message in messages)
        self.assertIn("APPLE_BODY_SENTINEL", rendered)
        self.assertEqual(messages[-1], {"role": "user", "content": "/apple"})


if __name__ == "__main__":
    unittest.main()
