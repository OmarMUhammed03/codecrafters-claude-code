import json
from dataclasses import dataclass, field
from typing import Any, Callable, Dict


class ToolExecutionError(Exception):
    pass


@dataclass
class Tool:
    name: str
    description: str
    parameters: Dict[str, Any]
    execute_fn: Callable[[Dict[str, Any]], str]

    def to_openai_tool(self) -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def execute(self, arguments: Dict[str, Any]) -> str:
        return self.execute_fn(arguments)


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        if name not in self._tools:
            raise ToolExecutionError(f"Unknown tool: {name}")
        return self._tools[name]

    def to_tools_list(self) -> list[Dict[str, Any]]:
        return [tool.to_openai_tool() for tool in self._tools.values()]

    def dispatch(self, name: str, raw_arguments: str) -> str:
        tool = self.get(name)
        try:
            arguments = json.loads(raw_arguments) if raw_arguments else {}
        except json.JSONDecodeError as e:
            raise ToolExecutionError(f"Invalid tool arguments: {e}")
        return tool.execute(arguments)


def read_tool_execute(arguments: Dict[str, Any]) -> str:
    file_path = arguments.get("file_path")
    if not file_path:
        raise ToolExecutionError("Missing required argument: file_path")
    try:
        with open(file_path, "r") as f:
            return f.read()
    except Exception as e:
        raise ToolExecutionError(f"Error reading file {file_path}: {e}")
    
def write_tool_execute(arguments: Dict[str, Any]) -> str:
    file_path = arguments.get("file_path")
    content = arguments.get("content")
    if not file_path or content is None:
        raise ToolExecutionError("Missing required arguments: file_path and content")
    try:
        with open(file_path, "w") as f:
            f.write(content)
        return f"Successfully wrote to {file_path}"
    except Exception as e:
        raise ToolExecutionError(f"Error writing to file {file_path}: {e}")


READ_TOOL = Tool(
    name="Read",
    description="Read and return the contents of a file",
    parameters={
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "The path to the file to read",
            }
        },
        "required": ["file_path"],
    },
    execute_fn=read_tool_execute,
)

WRITE_TOOL = Tool(
    name="Write",
    description="Write content to a file",
    parameters={
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "The path to the file to write to",
            },
            "content": {
                "type": "string",
                "description": "The content to write to the file",
            },
        },
        "required": ["file_path", "content"],
    },
    execute_fn=lambda args: write_tool_execute(args)
)
    