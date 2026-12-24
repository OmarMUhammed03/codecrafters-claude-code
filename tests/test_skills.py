import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.skills import (
    SkillRegistry,
    build_initial_messages,
    parse_slash_command,
)


class SkillRegistryTests(unittest.TestCase):
    def write_skill(
        self, root: Path, name: str, frontmatter: str, body: str
    ) -> None:
        skill_dir = root / name
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text(
            f"---\n{frontmatter}\n---\n\n{body}",
            encoding="utf-8",
        )

    def test_loads_metadata_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_skill(
                root,
                "apple",
                "name: apple\ndescription: Reports the deploy target.",
                "APPLE_BODY_SENTINEL",
            )
            self.write_skill(
                root,
                "commit",
                "name: commit\ndescription: Commits changes.",
                "COMMIT_BODY_SENTINEL",
            )
            registry = SkillRegistry.load(root)
            self.assertEqual(registry.names(), ["apple", "commit"])
            messages = build_initial_messages("hello", registry)
            rendered = "\n".join(message["content"] for message in messages)
            self.assertNotIn("APPLE_BODY_SENTINEL", rendered)
            self.assertNotIn("COMMIT_BODY_SENTINEL", rendered)
            self.assertIn("Reports the deploy target.", rendered)
            self.assertIn("Commits changes.", rendered)
            self.assertEqual(messages[-1], {"role": "user", "content": "hello"})

    def test_load_does_not_read_body(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill_dir = root / "weird"
            skill_dir.mkdir()
            (skill_dir / "SKILL.md").write_bytes(
                b"---\nname: weird\ndescription: A skill\n---\n\n"
                b"\xff\xfe invalid utf-8\n"
            )
            registry = SkillRegistry.load(root)
            self.assertEqual(registry.names(), ["weird"])
            self.assertEqual(registry.get("weird").description, "A skill")
            messages = build_initial_messages("/weird", registry)
            self.assertIn("could not be read", messages[1]["content"])

    def test_multiline_description(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_skill(
                root,
                "commit",
                "name: commit\ndescription:\n"
                "  This skill allows you to commit changes to a Git repository.\n"
                "  It stages all changes and creates a commit with the "
                "provided message.\n",
                "body",
            )
            registry = SkillRegistry.load(root)
            self.assertEqual(
                registry.get("commit").description,
                "This skill allows you to commit changes to a Git repository. "
                "It stages all changes and creates a commit with the provided message.",
            )

    def test_quoted_description(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_skill(
                root,
                "quoted",
                'name: quoted\ndescription: "Reports: the deploy target"',
                "body",
            )
            registry = SkillRegistry.load(root)
            self.assertEqual(
                registry.get("quoted").description, "Reports: the deploy target"
            )

    def test_block_scalar_description(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_skill(
                root,
                "block",
                "name: block\ndescription: >\n  Line one\n  line two\n",
                "body",
            )
            registry = SkillRegistry.load(root)
            self.assertEqual(
                registry.get("block").description, "Line one line two"
            )

    def test_slash_loads_body_and_excludes_other_bodies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_skill(
                root,
                "apple",
                "name: apple\ndescription: Apple skill.",
                "APPLE_BODY_SENTINEL",
            )
            self.write_skill(
                root,
                "commit",
                "name: commit\ndescription: Commit skill.",
                "COMMIT_BODY_SENTINEL",
            )
            registry = SkillRegistry.load(root)
            prompt = "/apple do the thing"
            messages = build_initial_messages(prompt, registry)
            rendered = "\n".join(message["content"] for message in messages)
            self.assertIn("APPLE_BODY_SENTINEL", rendered)
            self.assertNotIn("COMMIT_BODY_SENTINEL", rendered)
            self.assertEqual(messages[-1], {"role": "user", "content": prompt})
            skill_message = next(
                message["content"]
                for message in messages
                if message["role"] == "system"
                and "APPLE_BODY_SENTINEL" in message["content"]
            )
            self.assertIn("do the thing", skill_message)

    def test_arguments_substitution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_skill(
                root,
                "echo",
                "name: echo\ndescription: Echoes arguments.",
                "Reply with: $ARGUMENTS",
            )
            registry = SkillRegistry.load(root)
            messages = build_initial_messages("/echo one two", registry)
            rendered = "\n".join(message["content"] for message in messages)
            self.assertIn("Reply with: one two", rendered)
            self.assertNotIn("$ARGUMENTS", rendered)

    def test_unknown_slash_passes_through(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_skill(
                root,
                "apple",
                "name: apple\ndescription: Apple skill.",
                "APPLE_BODY_SENTINEL",
            )
            registry = SkillRegistry.load(root)
            prompt = "/nope secret"
            messages = build_initial_messages(prompt, registry)
            rendered = "\n".join(message["content"] for message in messages)
            self.assertNotIn("APPLE_BODY_SENTINEL", rendered)
            self.assertEqual(messages[-1], {"role": "user", "content": prompt})

    def test_skills_dir_env_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"SKILLS_DIR": tmp}
        ):
            root = Path(tmp)
            self.write_skill(
                root,
                "env",
                "name: env\ndescription: Env skill.",
                "BODY",
            )
            registry = SkillRegistry.load()
            self.assertEqual(registry.names(), ["env"])

    def test_missing_skills_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            registry = SkillRegistry.load(Path(tmp) / "missing")
            self.assertEqual(len(registry), 0)
            messages = build_initial_messages("hello", registry)
            self.assertEqual(messages, [{"role": "user", "content": "hello"}])

    def test_index_can_be_disabled(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_skill(
                root,
                "apple",
                "name: apple\ndescription: Apple skill.",
                "APPLE_BODY_SENTINEL",
            )
            registry = SkillRegistry.load(root)
            messages = build_initial_messages(
                "hello", registry, enable_index=False
            )
            self.assertEqual(messages, [{"role": "user", "content": "hello"}])

    def test_parse_slash_command(self) -> None:
        self.assertEqual(parse_slash_command("/apple"), ("apple", ""))
        self.assertEqual(
            parse_slash_command("   /commit fix bug"), ("commit", "fix bug")
        )
        self.assertIsNone(parse_slash_command("hello /apple"))
        self.assertIsNone(parse_slash_command("/"))


if __name__ == "__main__":
    unittest.main()
