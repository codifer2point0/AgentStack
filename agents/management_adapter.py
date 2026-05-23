from __future__ import annotations

"""Adapter to use the existing management agent programmatically.

Goal: allow `chat2` (and other code) to "chat with the management agent"
while reusing the existing routing logic in `agents/manager_agent.py`.

This adapter routes every user message through `route_message(text)`.
Routing decides whether to call:
- ToolRouterAgent (for /tools or JSON tool calls)
- TxtBotAgent (for /ingest or PDF Q&A)
- specialty coding / web / math / file / weather / wikipedia / code-tools
- OllamaChatAgent (default)

No new model prompting rules are introduced here.
"""

import os
import sys

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from agents.manager_agent import route_message


class ManagementChat:
    """Minimal programmatic interface for the management agent."""

    def chat(self, text: str) -> str:
        return route_message(text)

