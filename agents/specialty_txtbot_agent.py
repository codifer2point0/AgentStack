from __future__ import annotations

"""TxtBot specialty agent.

Strict prompt behavior:
- Only handles PDF review and question answering.
- If user asks for ingestion/Q&A, it calls TxtBot's CLI logic by importing TxtBot/TxtBot/txtbot.py.
- Never answers questions not grounded in ingested PDF context.

Routing is done by the management agent; this agent assumes the input is relevant.
"""

import os
import sys


_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)


from TxtBot.txtbot import TxtBot


class TxtBotAgent:
    def __init__(self):
        self.bot = TxtBot()

    def run(self, text: str) -> str:
        t = text.strip()
        if t.startswith("/ingest"):
            arg = t.split(" ", 1)[1].strip() if " " in t else ""
            return self.bot.ingest_path(arg)
        if t.startswith("/ask"):
            q = t.split(" ", 1)[1].strip() if " " in t else ""
            return self.bot.ask(q)

        # default: treat as question
        if t.startswith("/"):
            # For txtbot, only allow known commands
            if t.startswith("/status"):
                return self.bot.status()
            if t.startswith("/clear"):
                return self.bot.clear()
            return "TxtBotAgent: unsupported command for TxtBot. Use /ingest or /ask."

        return self.bot.ask(t)

