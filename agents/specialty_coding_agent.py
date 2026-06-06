from __future__ import annotations

"""Coding specialty agent.

Strict behavior:
- Treat input as a coding/debugging request.
- Use Ollama via the existing chat model only; do not call external web tools.

Implementation approach:
- For now, delegate to root `chat5.22.py` ChatAgent with tools enabled.
- We keep it simple: the coding agent uses chat5.22's tool loop.
"""

import os
import sys

# Ensure repo root is on sys.path
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from agents.response_utils import envelope


class CodingAgent:
    def __init__(self):
        self.chat = None
        try:
            from agents.chat5_22_adapter import OllamaToolChat

            self.chat = OllamaToolChat()
        except Exception as e:
            self._load_error = str(e)

    def run(self, text: str) -> str:
        if getattr(self, "chat", None) is None:
            return envelope(
                agent="CodingAgent",
                ok=False,
                kind="execution_error",
                message="CodingAgent unavailable",
                data={"error": getattr(self, "_load_error", "backend not installed")},
            )
        try:
            return self.chat.chat(text)
        except Exception as e:
            return envelope(
                agent="CodingAgent",
                ok=False,
                kind="execution_error",
                message="CodingAgent run failed",
                data={"error": str(e)},
            )

