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


_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from agents.chat5_22_adapter import OllamaToolChat


class CodingAgent:
    def __init__(self):
        self.chat = OllamaToolChat()

    def run(self, text: str) -> str:
        return self.chat.chat(text)

