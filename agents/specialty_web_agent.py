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
        tl = t.lower()

        if tl.startswith("/web_search") or tl.startswith("/ddg") or tl.startswith("/duckduckgo"):
            q = t.split(" ", 1)[1].strip() if " " in t else ""
            if not q:
                return "WebAgent error: missing search query. Usage: /web_search <query>."
            try:
                return execute_tool("web_search", {"query": q})
            except Exception as e:
                return f"WebAgent error: search failed ({e})"

        if tl.startswith("/url_scrape"):
            url = t.split(" ", 1)[1].strip() if " " in t else ""
            if not url:
                return "WebAgent error: missing URL. Usage: /url_scrape <url>."
            try:
                return execute_tool("url_scrape", {"url": url})
            except Exception as e:
                return f"WebAgent error: scrape failed ({e})"

        # Heuristic natural-language duckduckgo intent
        if "duckduckgo" in tl:
            import re
            q = re.sub(r"\b(can you|please|find|search|use|on|via|for|to)\b", " ", t, flags=re.IGNORECASE).strip()
            q = re.sub(r"\bduckduckgo\b", " ", q, flags=re.IGNORECASE)
            q = re.sub(r"\s+", " ", q).strip(" .,:;!?")
            if len(q) < 3:
                return "WebAgent error: missing search query in natural language duckduckgo request."
            try:
                return execute_tool("web_search", {"query": q})
            except Exception as e:
                return f"WebAgent error: search failed ({e})"

        # JSON tool calls
        if t.startswith("{") and t.endswith("}"):
            try:
                data: Dict[str, Any] = json.loads(t)
            except json.JSONDecodeError:
                return "WebAgent error: invalid JSON payload."
            except Exception as e:
                return f"WebAgent error: malformed JSON payload ({e})"
            if isinstance(data, dict) and "tool" in data:
                tool_name = str(data["tool"]).strip().lower()
                args = data.get("args", {}) or {}
                if tool_name in {"web_search", "duckduckgo_search"}:
                    q = str(args.get("query", "")).strip()
                    if not q:
                        return "WebAgent error: missing 'query' for web_search."
                    try:
                        return execute_tool("web_search", {"query": q, **(args if isinstance(args, dict) else {})})
                    except Exception as e:
                        return f"WebAgent error: search failed ({e})"
                if tool_name == "url_scrape":
                    url = str(args.get("url", "")).strip()
                    if not url:
                        return "WebAgent error: missing 'url' for url_scrape."
                    try:
                        return execute_tool("url_scrape", {"url": url, **(args if isinstance(args, dict) else {})})
                    except Exception as e:
                        return f"WebAgent error: scrape failed ({e})"
                return "WebAgent error: unsupported JSON tool. Supported: web_search, url_scrape."

        return "WebAgent: unsupported request. Use /web_search, /ddg, /duckduckgo, or /url_scrape."

