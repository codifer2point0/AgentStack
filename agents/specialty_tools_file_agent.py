from __future__ import annotations

"""File abilities specialty agent.

Handles:
- /file_read <path>
- /file_write <path> <content>
- /file_list [dir]

Also supports JSON tool calls via the tool router.
"""


import json
import os
from typing import Any, Dict

from tools import execute_tool



class FileAgent:

    def run(self, text: str) -> str:
        t = (text or "").strip()
        if not t:
            return "No request provided."

        # If explicit JSON tool call, forward to tool agent.
        try:
            candidate = t.strip()
            if candidate.startswith("{") and candidate.endswith("}"):
                data = json.loads(candidate)
                if isinstance(data, dict) and "tool" in data:
                    return execute_tool(data["tool"], data.get("args", {}))
        except json.JSONDecodeError:
            return "FileAgent: invalid JSON payload."
        except Exception as e:
            return f"FileAgent: tool execution failed ({e})"

        # CLI-style commands
        if t.startswith("/file_list"):
            parts = t.split(" ", 1)
            directory = parts[1] if len(parts) > 1 else "."
            return execute_tool("file_list", {"directory": directory})

        if t.startswith("/file_read"):
            parts = t.split(" ", 1)
            if len(parts) < 2:
                return "Usage: /file_read <path>"
            return execute_tool("file_read", {"filepath": parts[1]})

        if t.startswith("/file_write"):
            # format: /file_write <path> <content>
            parts = t.split(" ", 2)
            if len(parts) < 3:
                return "Usage: /file_write <path> <content>"
            return execute_tool("file_write", {"filepath": parts[1], "content": parts[2]})

        return "FileAgent: unsupported request. Use /file_read, /file_write, or /file_list."


