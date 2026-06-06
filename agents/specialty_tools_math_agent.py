from __future__ import annotations

"""Math/calculator specialty agent.

Strict prompt behavior:
- Only handles calculator/math-like requests via the existing repo tool `calculator`.
- Never invent tool arguments.
- Only returns tool results.

Accepted formats:
- `/calculator <expression>`
- JSON tool call: {"tool": "calculator", "args": {"expression": "..."}}
"""

import json
import os
import sys
from typing import Any, Dict

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from tools import execute_tool


class MathAgent:
    def run(self, text: str) -> str:
        t = text.strip()

        if t.startswith("/calculator"):
            expr = t.split(" ", 1)[1].strip() if " " in t else ""
            if not expr:
                return "MathAgent: missing expression. Usage: /calculator <expression>"
            return execute_tool("calculator", {"expression": expr})

        if t.startswith("{") and t.endswith("}"):
            try:
                data: Dict[str, Any] = json.loads(t)
                if isinstance(data, dict) and data.get("tool") == "calculator":
                    args = data.get("args", {})
                    expr = str(args.get("expression", "")).strip()
                    if not expr:
                        return "MathAgent: missing expression in JSON tool call."
                    return execute_tool("calculator", {"expression": expr})
            except json.JSONDecodeError:
                return "MathAgent: invalid JSON payload."
            except Exception as e:
                return f"MathAgent: tool execution failed ({e})"

        return "MathAgent: unsupported request. Use /calculator or a JSON calculator tool call."

