import argparse
import os
import sys
import json
from openai import OpenAI, AuthenticationError, APIError

from app.tools import WRITE_TOOL, READ_TOOL, BASH_TOOL, ToolRegistry, ToolExecutionError
from app.skills import SkillRegistry, build_initial_messages


API_KEY = os.getenv("OPENROUTER_API_KEY")
BASE_URL = os.getenv("OPENROUTER_BASE_URL", default="https://openrouter.ai/api/v1")
MODEL = os.getenv("OPENROUTER_MODEL", default="anthropic/claude-haiku-4.5")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", default="512"))
MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", default="10"))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    args = p.parse_args()

    if not API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set. CodeCrafters sets it when you run `codecrafters test` or `codecrafters submit`. To run your program directly, set it to your own OpenRouter key.")

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

    registry = ToolRegistry()
    registry.register(READ_TOOL)
    registry.register(WRITE_TOOL)
    registry.register(BASH_TOOL)
    skills = SkillRegistry.load()
    messages = build_initial_messages(args.p, skills)

    for _ in range(MAX_ITERATIONS):
        try:
            chat = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=registry.to_tools_list(),
                max_tokens=MAX_TOKENS,
            )
        except AuthenticationError:
            print("Invalid OpenRouter API key or authentication failure.")
            sys.exit(1)
        except APIError as e:
            print(f"OpenRouter API error: {e}")
            sys.exit(1)
        if not chat.choices or len(chat.choices) == 0:
            raise RuntimeError("no choices in response")

        choice = chat.choices[0]
        message = choice.message

        # Record the assistant's reply so the next turn sees the tool calls.
        assistant_message = {"role": "assistant", "content": message.content}
        if message.tool_calls:
            assistant_message["tool_calls"] = [
                {
                    "id": tool_call.id,
                    "type": "function",
                    "function": {
                        "name": tool_call.function.name,
                        "arguments": tool_call.function.arguments,
                    },
                }
                for tool_call in message.tool_calls
            ]
        messages.append(assistant_message)

        if choice.finish_reason == "tool_calls":
            # Execute each requested tool and feed the results back into the loop.
            for tool_call in message.tool_calls:
                try:
                    result = registry.dispatch(
                        tool_call.function.name, tool_call.function.arguments
                    )
                except (ToolExecutionError, json.JSONDecodeError) as e:
                    print(str(e))
                    sys.exit(1)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": result,
                    }
                )
            continue

        # The model produced a final text answer: print it and exit.
        print(message.content or "")
        return

    raise RuntimeError("agent loop exceeded max iterations without a final answer")


if __name__ == "__main__":
    main()
