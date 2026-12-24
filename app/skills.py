import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ENABLE_SKILL_INDEX = True

_KEY_RE = re.compile(r"^([^:#][^:]*?)\s*:\s*(.*)$")
_ARGUMENT_RE = re.compile(
    r"(?<![A-Za-z0-9_])(\$\{ARGUMENTS\}|\$ARGUMENTS)(?![A-Za-z0-9_])"
)


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    path: Path

    def read_body(self) -> str:
        return _read_body(self.path)


class SkillRegistry:
    def __init__(self, skills: dict[str, Skill]) -> None:
        self._skills = skills

    @classmethod
    def load(cls, root: str | Path | None = None) -> "SkillRegistry":
        root_path = Path(root) if root is not None else Path(
            os.environ.get("SKILLS_DIR") or ".claude/skills"
        )
        skills: dict[str, Skill] = {}
        try:
            entries = sorted(
                (path for path in root_path.iterdir() if path.is_dir()),
                key=lambda path: path.name,
            )
        except OSError:
            entries = []

        for skill_dir in entries:
            skill_path = skill_dir / "SKILL.md"
            if not skill_path.is_file():
                continue
            metadata = _read_frontmatter(skill_path)
            if metadata is None:
                print(
                    f"warning: skipping {skill_path}: "
                    "invalid or unreadable frontmatter",
                    file=sys.stderr,
                )
                continue
            name = (metadata.get("name") or "").strip() or skill_dir.name
            description = (metadata.get("description") or "").strip()
            if name in skills:
                print(
                    f"warning: duplicate skill name '{name}' in {skill_dir}; "
                    f"keeping {skills[name].path}",
                    file=sys.stderr,
                )
                continue
            skills[name] = Skill(
                name=name,
                description=description,
                path=skill_path,
            )
        return cls(skills)

    def get(self, name: str) -> Skill | None:
        return self._skills.get(name)

    def names(self) -> list[str]:
        return sorted(self._skills)

    def __len__(self) -> int:
        return len(self._skills)

    def render_index(self) -> str:
        if not self._skills:
            return ""
        lines = ["Available skills (invoke with /name):"]
        for skill in sorted(self._skills.values(), key=lambda item: item.name):
            description = " ".join(skill.description.split())
            lines.append(
                f"- {skill.name}: {description}" if description else f"- {skill.name}"
            )
        return "\n".join(lines)


def parse_slash_command(prompt: str) -> tuple[str, str] | None:
    stripped = prompt.lstrip()
    if not stripped.startswith("/"):
        return None
    match = re.match(r"^/(\S+)(?:\s+([\s\S]*))?$", stripped)
    if match is None:
        return None
    return match.group(1), (match.group(2) or "").strip()


def build_initial_messages(
    prompt: str,
    registry: SkillRegistry,
    *,
    enable_index: bool | None = None,
) -> list[dict[str, str]]:
    if enable_index is None:
        enable_index = ENABLE_SKILL_INDEX

    messages: list[dict[str, str]] = []
    if enable_index:
        index = registry.render_index()
        if index:
            messages.append({"role": "system", "content": index})

    invocation = parse_slash_command(prompt)
    if invocation is not None:
        name, args = invocation
        skill = registry.get(name)
        if skill is not None:
            try:
                body = skill.read_body()
            except (OSError, UnicodeDecodeError) as exc:
                messages.append(
                    {
                        "role": "system",
                        "content": (
                            f"The skill '{skill.name}' could not be read: {exc}. "
                            "Continue with the user's request using your best judgment."
                        ),
                    }
                )
            else:
                instruction = _skill_instructions(skill.name, body, args)
                messages.append({"role": "system", "content": instruction})

    messages.append({"role": "user", "content": prompt})
    return messages


def _skill_instructions(name: str, body: str, args: str) -> str:
    if _ARGUMENT_RE.search(body):
        body = _ARGUMENT_RE.sub(lambda _match: args, body)
    elif args:
        if body.strip():
            body = f"{body.rstrip()}\n\nUser arguments: {args}"
        else:
            body = f"User arguments: {args}"
    return (
        f'The user invoked the "{name}" skill. Follow its instructions.\n\n'
        f'<skill name="{name}">\n{body.strip()}\n</skill>'
    )


def _read_frontmatter(path: Path) -> dict[str, str] | None:
    try:
        with path.open("rb") as handle:
            first = handle.readline()
            if not first:
                return {}
            if first.lstrip(b"\xef\xbb\xbf").strip() != b"---":
                return {}
            lines: list[str] = []
            for raw in handle:
                if raw.strip() == b"---":
                    return _parse_frontmatter(lines)
                lines.append(raw.decode("utf-8"))
            return None
    except (OSError, UnicodeDecodeError):
        return None


def _read_body(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    if lines and lines[0].lstrip("\ufeff").strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                return "".join(lines[index + 1 :]).strip()
    return text.strip()


def _parse_frontmatter(lines: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    index = 0
    total = len(lines)
    while index < total:
        line = lines[index]
        if not line.strip() or line.lstrip().startswith("#"):
            index += 1
            continue
        if line[0] in " \t":
            index += 1
            continue
        match = _KEY_RE.match(line)
        if match is None:
            index += 1
            continue
        key = match.group(1).strip()
        value = match.group(2).strip()
        index += 1

        if value in ("|", ">", "|-", ">-", "|+", ">+"):
            style = value[0]
            chomp = len(value) > 1
            block: list[str] = []
            while index < total:
                candidate = lines[index]
                if candidate.strip() == "":
                    block.append("")
                    index += 1
                elif candidate[0] in " \t":
                    block.append(candidate.strip())
                    index += 1
                else:
                    break
            text = "\n".join(block) if style == "|" else " ".join(
                part for part in block if part
            )
            if chomp:
                text = text.rstrip("\n")
            elif style == "|" and block and block[-1] != "":
                text += "\n"
            result[key] = _unquote(text)
            continue

        if value == "":
            block = []
            while index < total:
                candidate = lines[index]
                if candidate.strip() == "":
                    block.append("")
                    index += 1
                elif candidate[0] in " \t":
                    block.append(candidate.strip())
                    index += 1
                else:
                    break
            value = " ".join(part for part in block if part)

        result[key] = _unquote(value)

    return result


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        inner = value[1:-1]
        if value[0] == "'":
            return inner.replace("''", "'")
        return inner.replace('\\"', '"').replace("\\\\", "\\")
    return value
