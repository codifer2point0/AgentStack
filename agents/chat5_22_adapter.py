from __future__ import annotations

"""Small adapter to use the existing ChatAgent programmatically."""

import os
import sys

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from agents.chat5_22 import ChatAgentProgram


class OllamaToolChat:
    def __init__(self):
        self._impl = ChatAgentProgram(enable_memory=False, enable_rag=False, enable_tools=True)

    def chat(self, text: str) -> str:
        return self._impl.chat(text)

