from __future__ import annotations

import os
import sys

from agents.response_utils import normalize_text_response, envelope


_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)


try:
    from TxtBot.txtbot import TxtBot
except Exception:  # pragma: no cover - optional dependency path
    TxtBot = None


class TxtBotAgent:
    def run(self, text: str) -> str:
        t = (text or "").strip()
        if t.startswith("/ingest"):
            arg = t.split(" ", 1)[1].strip() if " " in t else ""
            if not arg:
                return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="missing_arg", message="Missing path for /ingest. Example: /ingest C:\\docs\\file.pdf"))
            if TxtBot is None:
                return "TxtBotAgent: TxtBot backend is not installed. Install the TxtBot package or disable /ingest routing."
            try:
                return TxtBot().ingest_path(arg)
            except Exception as e:
                return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="backend_error", message=f"ingest failed ({e})"))

        if t.startswith("/ask"):
            q = t.split(" ", 1)[1].strip() if " " in t else ""
            print('TxtBotAgent /ask q=', repr(q))
            if not q:
                return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="missing_arg", message="Missing question for /ask. Example: /ask What is the invoice total?"))
            if TxtBot is None:
                return "TxtBotAgent: TxtBot backend is not installed. Install the TxtBot package or disable /ask routing."
            try:
                return TxtBot().ask(q)
            except Exception as e:
                return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="backend_error", message=f"ask failed ({e})"))

        if t.startswith("/guide"):
            arg = t.split(" ", 1)[1].strip() if " " in t else ""
            if not arg:
                return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="missing_arg", message="Missing topic for /guide. Example: /guide onboarding"))
            if TxtBot is None:
                return "TxtBotAgent: TxtBot backend is not installed."
            try:
                return TxtBot().build_guide(arg)
            except Exception as e:
                return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="backend_error", message=f"guide failed ({e})"))

        if t.startswith("/chem"):
            arg = t.split(" ", 1)[1].strip() if " " in t else ""
            if not arg:
                return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="missing_arg", message="Missing topic for /chem. Example: /chem onboarding"))
            if TxtBot is None:
                return "TxtBotAgent: TxtBot backend is not installed."
            try:
                return TxtBot().build_chemistry(arg)
            except Exception as e:
                return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="backend_error", message=f"chem failed ({e})"))

        if t.startswith("/dia"):
            parts = t.split(" ", 1)[1].strip().split(" ") if " " in t else [""]
            topic = parts[0] if parts else ""
            kind = parts[1] if len(parts) > 1 else "flowchart"
            if not topic:
                return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="missing_arg", message="Missing topic for /dia. Example: /dia onboarding flowchart"))
            if TxtBot is None:
                return "TxtBotAgent: TxtBot backend is not installed."
            try:
                return TxtBot().build_diagram(topic, kind)
            except Exception as e:
                return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="backend_error", message=f"diagram failed ({e})"))

        if t.startswith("/checklist"):
            arg = t.split(" ", 1)[1].strip() if " " in t else ""
            if not arg:
                return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="missing_arg", message="Missing topic for /checklist. Example: /checklist employee onboarding"))
            if TxtBot is None:
                return "TxtBotAgent: TxtBot backend is not installed."
            try:
                return TxtBot().build_checklist(arg)
            except Exception as e:
                return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="backend_error", message=f"checklist failed ({e})"))

        if t.startswith("/"):
            if t.startswith("/status"):
                if TxtBot is None:
                    return "TxtBotAgent: TxtBot backend is not installed."
                try:
                    return TxtBot().status()
                except Exception as e:
                    return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="backend_error", message=f"status failed ({e})"))
            if t.startswith("/clear"):
                if TxtBot is None:
                    return "TxtBotAgent: TxtBot backend is not installed."
                try:
                    return TxtBot().clear()
                except Exception as e:
                    return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="backend_error", message=f"clear failed ({e})"))
            return "TxtBotAgent: unsupported command for TxtBot. Use /ingest or /ask."

        if TxtBot is None:
            return "TxtBotAgent: TxtBot backend is not installed. Install the TxtBot package before asking pdf/document questions."

        try:
            return TxtBot().ask(t)
        except Exception as e:
            return normalize_text_response(envelope(agent="TxtBotAgent", ok=False, kind="backend_error", message=f"ask failed ({e})"))

