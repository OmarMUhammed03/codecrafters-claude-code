import argparse
import os
import sys
import json
from openai import OpenAI, AuthenticationError, APIError

try:
    from .tools import ToolRegistry, READ_TOOL, ToolExecutionError
except ImportError:
    from tools import ToolRegistry, READ_TOOL, ToolExecutionError

API_KEY = os.getenv("OPENROUTER_API_KEY")
BASE_URL = os.getenv("OPENROUTER_BASE_URL", default="https://openrouter.ai/api/v1")
MODEL = os.getenv("OPENROUTER_MODEL", default="anthropic/claude-haiku-4.5")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", default="512"))

def main():
    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    args = p.parse_args()

    if not API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set. CodeCrafters sets it when you run `codecrafters test` or `codecrafters submit`. To run your program directly, set it to your own OpenRouter key.")

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

    registry = ToolRegistry()
    registry.register(READ_TOOL)

    try:
        chat = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": args.p}],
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

    message = chat.choices[0].message
    if chat.choices[0].finish_reason == "tool_calls":
        tool_call = message.tool_calls[0]
        try:
            result = registry.dispatch(tool_call.function.name, tool_call.function.arguments)
        except (ToolExecutionError, json.JSONDecodeError) as e:
            print(str(e))
            sys.exit(1)
        print(result)
    else:
        print("No tool calls made. Here's the response:")
        print(message.content)
if __name__ == "__main__":
    main()
