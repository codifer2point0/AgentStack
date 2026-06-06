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
            if not q:
                return "WikipediaAgent: missing query. Usage: /wikipedia <query>"
            try:
                return execute_tool("wikipedia", {"query": q})
            except json.JSONDecodeError:
                return "WikipediaAgent: invalid tool response."
            except Exception as e:
                return f"WikipediaAgent: query failed ({e})"

        if t.startswith("{") and t.endswith("}"):
            try:
                data: Dict[str, Any] = json.loads(t)
                if isinstance(data, dict) and data.get("tool") == "wikipedia":
                    args = data.get("args", {})
                    q = str(args.get("query", "")).strip()
                    if not q:
                        return "WikipediaAgent: missing 'query' in JSON tool call."
                    return execute_tool("wikipedia", {"query": q})
            except json.JSONDecodeError:
                return "WikipediaAgent: invalid JSON payload."
            except Exception as e:
                return f"WikipediaAgent: tool execution failed ({e})"

        return "WikipediaAgent: unsupported request. Use /wikipedia <query>."

