from __future__ import annotations

"""Code tools specialty agent.

Strict prompt behavior:
- Only executes code-related tools from `tools.py`:
  - code_read, code_write, code_search, code_explain, code_run
- Never invent tool arguments.
- Only returns tool results.

Accepted formats:
- `/code_read <path>`
- `/code_search <pattern> [directory]` (directory optional; if omitted uses '.')
- JSON tool calls for any of the code_* tools.

Note:
- For safety, this agent does not interpret free-form code requests; it only
  accepts explicit tool calls.
"""

import json
import os
import sys
from typing import Any, Dict

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from tools import execute_tool


class CodeToolsAgent:
    def run(self, text: str) -> str:
        t = text.strip()

        if t.startswith("/code_read"):
            path = t.split(" ", 1)[1].strip() if " " in t else ""
            return execute_tool("code_read", {"filepath": path})

        if t.startswith("/code_search"):
            rest = t.split(" ", 1)
            pattern = rest[1].strip() if len(rest) > 1 else ""
            # Optional directory as second token
            parts = pattern.split(" ")
            if len(parts) >= 2:
                pat = parts[0]
                directory = " ".join(parts[1:]).strip()
            else:
                pat = pattern
                directory = "."
            return execute_tool("code_search", {"pattern": pat, "directory": directory})

        # JSON tool calls
        if t.startswith("{") and t.endswith("}"):
            try:
                data: Dict[str, Any] = json.loads(t)
            except json.JSONDecodeError:
                return "CodeToolsAgent error: invalid JSON payload."
            except Exception as e:
                return f"CodeToolsAgent error: malformed JSON payload ({e})"
            if isinstance(data, dict) and "tool" in data:
                tool_name = data["tool"]
                args = data.get("args", {})
                if tool_name in {"code_read","code_write","code_search","code_explain","code_run"}:
                    if not isinstance(args, dict):
                        return f"CodeToolsAgent error: invalid args for {tool_name} (expected object)."
                    try:
                        return execute_tool(tool_name, args)
                    except Exception as e:
                        return f"CodeToolsAgent error: tool execution failed ({e})"

        return "CodeToolsAgent: unsupported request. Use /code_read, /code_search, or JSON tool calls for code_* tools."

