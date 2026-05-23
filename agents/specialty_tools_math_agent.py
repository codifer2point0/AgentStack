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
            return execute_tool("calculator", {"expression": expr})

        if t.startswith("{") and t.endswith("}"):
            data: Dict[str, Any] = json.loads(t)
            if isinstance(data, dict) and data.get("tool") == "calculator":
                return execute_tool("calculator", data.get("args", {}))

        return "MathAgent: unsupported request. Use /calculator or a JSON calculator tool call." 

