import argparse
import os
import sys
import json
from openai import OpenAI, AuthenticationError, APIError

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

    try:
        chat = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": args.p}],
            tools=[{
            "type": "function",
            "function": {
                "name": "Read",
                "description": "Read and return the contents of a file",
                "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                    "type": "string",
                    "description": "The path to the file to read"
                    }
                },
                "required": ["file_path"]
                }
            }
            }],
            max_tokens=512,
        )
    except AuthenticationError:
        print("Invalid OpenRouter API key or authentication failure.")
        sys.exit(1)
    except APIError as e:
        print(f"OpenRouter API error: {e}")
        sys.exit(1)    
    if not chat.choices or len(chat.choices) == 0:
        raise RuntimeError("no choices in response")

    if(chat.choices[0].finish_reason == "tool_calls"):
        tool_call = chat.choices[0].message.tool_calls[0]
        if tool_call.function.name == "Read":
            arguments = json.loads(tool_call.function.arguments)
            file_path = arguments["file_path"]
            try:
                with open(file_path, "r") as f:
                    file_contents = f.read()
            except Exception as e:
                print(f"Error reading file {file_path}: {e}")
                sys.exit(1)
            print(file_contents)
    else:
        print(chat.choices[0].message.content)
if __name__ == "__main__":
    main()
