from __future__ import annotations

"""Wikipedia abilities specialty agent.

Strict prompt behavior:
- Only supports the repo tool `wikipedia`.
- Never invent tool arguments.
- Only returns tool results.

Accepted formats:
- `/wikipedia <query>`
- JSON tool call: {"tool":"wikipedia","args":{"query":"..."}}
"""

import json
import os
import sys
from typing import Any, Dict

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from tools import execute_tool


class WikipediaAgent:
    def run(self, text: str) -> str:
        t = text.strip()

        if t.startswith("/wikipedia"):
            q = t.split(" ", 1)[1].strip() if " " in t else ""
            return execute_tool("wikipedia", {"query": q})

        if t.startswith("{") and t.endswith("}"):
            data: Dict[str, Any] = json.loads(t)
            if isinstance(data, dict) and data.get("tool") == "wikipedia":
                return execute_tool("wikipedia", data.get("args", {}))

        return "WikipediaAgent: unsupported request. Use /wikipedia <query>."


