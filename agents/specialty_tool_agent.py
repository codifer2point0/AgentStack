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
        if t.startswith("/tools"):
            return get_available_tools()

        # Accept strict JSON-only tool calls
        if t.startswith("{") and t.endswith("}"):
            data = json.loads(t)
            if isinstance(data, dict) and "tool" in data:
                tool_name = data["tool"]
                args = data.get("args", {})
                return execute_tool(tool_name, args)

        return "ToolRouterAgent: unsupported tool request format. Provide a JSON tool call like {\"tool\": \"calculator\", \"args\": {\"expression\": \"1+1\"}} or use /tools."

