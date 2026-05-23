from __future__ import annotations

"""Web abilities specialty agent.

Strict prompt behavior:
- Only answers web-related requests by directly executing the existing tool
  `web_search` and `url_scrape` from the repo.
- Never invent tool arguments.
- Only returns tool results (titles/snippets/text).

Input contract (what the manager should send):
- If user asks for web search: use /web_search behavior
- If user asks to scrape a URL: use /url_scrape behavior

Accepted formats:
- `/web_search <query>`
- `/url_scrape <url>`
- Or JSON tool call: {"tool": "web_search", "args": {"query": "..."}}

If not recognized, returns a deterministic message.
"""

import json
import os
import sys
from typing import Any, Dict

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from tools import execute_tool


class WebAgent:
    def run(self, text: str) -> str:
        t = text.strip()

        if t.startswith("/web_search"):
            q = t.split(" ", 1)[1].strip() if " " in t else ""
            return execute_tool("web_search", {"query": q})

        if t.startswith("/url_scrape"):
            url = t.split(" ", 1)[1].strip() if " " in t else ""
            return execute_tool("url_scrape", {"url": url})

        # JSON tool calls
        if t.startswith("{") and t.endswith("}"):
            data: Dict[str, Any] = json.loads(t)
            if isinstance(data, dict) and "tool" in data:
                tool_name = data["tool"]
                args = data.get("args", {})
                if tool_name in {"web_search", "url_scrape"}:
                    return execute_tool(tool_name, args)

        return "WebAgent: unsupported request for web specialty. Use /web_search or /url_scrape." 

