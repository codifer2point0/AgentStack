from __future__ import annotations

"""ToolRouter specialty agent.

Strict prompt behavior:
- If user requests a tool listing or a web/file/calculator tool call, it uses
  the existing `tools.py` registry.
- It NEVER invents tool arguments.

Input format:
- If the user provided a JSON object with keys {"tool": ..., "args": {...}}, it executes it.
- If the user asked for /tools, it returns get_available_tools().

This agent is deterministic and only returns tool results.
"""

import json
import os
import sys
from typing import Any, Dict


_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)


from tools import execute_tool, get_available_tools


class ToolRouterAgent:
    def run(self, text: str) -> str:
        t = text.strip()
        if not t:
            return "ToolRouterAgent: empty input. Use /tools or a JSON tool call like {\"tool\": \"calculator\", \"args\": {\"expression\": \"1+1\"}}."

        if t.startswith("/tools"):
            return get_available_tools()

        if t.startswith("{") and t.endswith("}"):
            try:
                data = json.loads(t)
                if isinstance(data, dict) and "tool" in data:
                    tool_name = str(data.get("tool", "")).strip()
                    if not tool_name:
                        return "ToolRouterAgent: missing tool name in JSON tool call."
                    args = data.get("args", {}) or {}
                    if not isinstance(args, dict):
                        return "ToolRouterAgent: args must be a JSON object."
                    return execute_tool(tool_name, args)
                return "ToolRouterAgent: unsupported JSON payload. Expected {\"tool\": \"...\", \"args\": {...}}."
            except json.JSONDecodeError:
                return "ToolRouterAgent: invalid JSON. Expected format: {\"tool\": \"...\", \"args\": {...}}"
            except Exception as e:
                return f"ToolRouterAgent: tool execution failed ({e})"

        return "ToolRouterAgent: unsupported tool request format. Use /tools or a JSON tool call."

