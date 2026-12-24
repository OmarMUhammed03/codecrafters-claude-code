[![progress-banner](https://backend.codecrafters.io/progress/claude-code/021b4ce7-56a6-4474-95e3-6d4383283b58)](https://app.codecrafters.io/users/OmarMUhammed03?r=2qF)

# Build Your own Claude Code (Python)

A Python implementation of the [CodeCrafters "Build Your own Claude Code"](https://codecrafters.io/challenges/claude-code) challenge: an LLM-powered coding assistant that runs an agent loop and performs actions through tool calls over an OpenAI-compatible API.

## What is done

- Agent loop with bounded iterations (`MAX_ITERATIONS`) in `app/main.py`.
- OpenRouter integration via the OpenAI SDK (`OPENROUTER_API_KEY`, `OPENROUTER_BASE_URL`, `OPENROUTER_MODEL`).
- CLI entry point using `-p` for the prompt.
- Tool system (`app/tools.py`): `Tool` dataclass, `ToolRegistry`, dispatch with argument validation.
- Skills registry (`app/skills.py`): loads `.claude/skills/*/SKILL.md` metadata (name/description) only; `/skill` prompts load and attach the skill body for the model call.
- Tools implemented:
  - `Read` — read file contents.
  - `Write` — write content to a file.
  - `Bash` — execute a shell command and return output.
- LSP transport client (`app/lsp_client.py`) for the LSP extension.

## What is to be done

### Skills
- Stack multiple skills.
- Run a script bundled with a skill.
- Let the model choose a skill.
- Run a skill in a subagent.

### Language Server Protocol
- Add the LSP tool.
- Find the implementation.
- Find the affected callers.
- Keep the analysis current.
- Repair edits with diagnostics.

## Running

1. Ensure `uv` is installed.
2. Set `OPENROUTER_API_KEY` (CodeCrafters sets this on submit).
3. Run `./your_program.sh` (entry point `app/main.py`).

## Submitting

```sh
codecrafters submit
```

**Note**: If you're viewing this repo on GitHub, head over to [codecrafters.io](https://codecrafters.io) to try the challenge.
