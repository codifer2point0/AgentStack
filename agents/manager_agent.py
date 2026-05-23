from __future__ import annotations

"""Management agent.

Routes a user message to one of the specialty agents using strict rules:
- If the message contains a tool call request ("/tools", "tool:" or a JSON with "tool"), route to ToolRouter agent.
- If the message is about PDF ingestion or PDF questions, route to TxtBot agent.
- If the message is a general chat request (no explicit tool/system requirement), route to OllamaChat agent.
- If the message looks like code/repair/debug, route to Coding agent.

All specialty agents must be called with the same message, and the manager returns
only the specialty agent's final answer.
"""

import os
import sys
import json
from typing import Optional


# Ensure repo root is on sys.path
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)


def _looks_like_tool_call(text: str) -> bool:
    t = text.lower().strip()
    if t.startswith("/tools"):
        return True
    if '"tool"' in t and t.startswith("{"):
        return True
    if t.startswith("tool:"):
        return True
    return False


def _looks_like_pdf_task(text: str) -> bool:
    t = text.lower()
    # Prefer explicit TxtBot commands first; otherwise avoid catching /file_read ... .
    return ("/ingest" in t) or ("txtbot" in t) or ("/ask" in t and ("pdf" in t or "document" in t))



def _looks_like_code_task(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in ["debug", "fix", "patch", "error", "exception", "traceback", "code:", "refactor", "test"])


def _looks_like_web_task(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in ["web_search", "url_scrape", "/web_search", "/url_scrape", "scrape", "duckduckgo", "bing.com"])


def _looks_like_math_task(text: str) -> bool:
    t = text.lower().strip()
    # Only treat as math when the user uses the explicit command.
    # This prevents accidental routing of normal text that mentions calculator/math.
    return t.startswith("/calculator") or t.startswith("calculator ")



def _looks_like_file_task(text: str) -> bool:
    t = text.lower().strip()
    # Only treat as file ops when the user uses the explicit command.
    return t.startswith("/file_read") or t.startswith("/file_list")



def _looks_like_weather_task(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in ["/weather", "weather"])


def _looks_like_wikipedia_task(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in ["/wikipedia", "wikipedia"])


def _looks_like_code_tools_task(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in ["/code_read", "/code_write", "/code_search", "/code_explain", "/code_run", "code_search", "code_run", "code_read", "code_write"])



def route_message(text: str) -> str:
    if _looks_like_tool_call(text):
        from agents.specialty_tool_agent import ToolRouterAgent

        return ToolRouterAgent().run(text)

    if _looks_like_pdf_task(text):
        from agents.specialty_txtbot_agent import TxtBotAgent

        return TxtBotAgent().run(text)

    if _looks_like_code_task(text):
        from agents.specialty_coding_agent import CodingAgent

        return CodingAgent().run(text)

    if _looks_like_web_task(text):
        from agents.specialty_web_agent import WebAgent

        return WebAgent().run(text)

    if _looks_like_math_task(text):
        from agents.specialty_tools_math_agent import MathAgent

        return MathAgent().run(text)

    if _looks_like_file_task(text):
        from agents.specialty_tools_file_agent import FileAgent

        return FileAgent().run(text)

    if _looks_like_weather_task(text):
        from agents.specialty_tools_weather_agent import WeatherAgent

        return WeatherAgent().run(text)

    if _looks_like_wikipedia_task(text):
        from agents.specialty_tools_wikipedia_agent import WikipediaAgent

        return WikipediaAgent().run(text)

    if _looks_like_code_tools_task(text):
        from agents.specialty_tools_code_agent import CodeToolsAgent

        return CodeToolsAgent().run(text)

    from agents.specialty_ollama_chat_agent import OllamaChatAgent

    return OllamaChatAgent().run(text)



def main():
    print("=== Management Agent ===")
    while True:
        try:
            msg = input("You: ").strip()
            if not msg:
                continue
            if msg in ["/quit", "/exit", "quit", "exit"]:
                break
            resp = route_message(msg)
            # Defensive printing: CLI sometimes shows nothing if resp is empty/whitespace.
            if not isinstance(resp, str):
                resp_str = json.dumps(resp, ensure_ascii=False)
            else:
                resp_str = resp
            print("Agent:", resp_str)
            print("Agent(repr):", repr(resp_str))

        except KeyboardInterrupt:
            break
        except Exception as e:
            print("Error:", e)


if __name__ == "__main__":
    main()

