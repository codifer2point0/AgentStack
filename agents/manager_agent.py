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
import time
from typing import Optional, Callable


# Ensure repo root is on sys.path
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)


def _looks_like_tool_call(text: str) -> bool:
    t = text.strip()
    tl = t.lower()
    if tl.startswith("/tools"):
        return True
    if tl.startswith("tool:"):
        return True
    # Safer JSON detection: only accept object JSON that includes "tool"
    if t.startswith("{") and t.endswith("}"):
        try:
            data = json.loads(t)
            return isinstance(data, dict) and "tool" in data
        except Exception:
            return False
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
    return any(
        k in t
        for k in [
            "web_search",
            "url_scrape",
            "/web_search",
            "/url_scrape",
            "/ddg",
            "/duckduckgo",
            "duckduckgo",
            "scrape",
            "bing.com",
        ]
    )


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
    t = text.lower().strip()
    return t.startswith("/weather") or (" weather " in f" {t} ")


def _looks_like_wikipedia_task(text: str) -> bool:
    t = text.lower().strip()
    return t.startswith("/wikipedia") or (" wikipedia " in f" {t} ")


def _looks_like_code_tools_task(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in ["/code_read", "/code_write", "/code_search", "/code_explain", "/code_run", "code_search", "code_run", "code_read", "code_write"])



def _emit_routing_debug(meta: dict) -> None:
    if os.getenv("MANAGER_DEBUG_ROUTING", "0") != "1":
        return
    try:
        print("[ROUTING_DEBUG]", json.dumps(meta, ensure_ascii=False))
    except Exception:
        print("[ROUTING_DEBUG]", repr(meta))


def _run_with_meta(agent_name: str, rule: str, run_fn: Callable[[], str]) -> str:
    start = time.perf_counter()
    timeout_flag = False
    error = None
    response = ""
    try:
        response = run_fn()
        return response
    except Exception as e:
        error = str(e)
        raise
    finally:
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        s = (response or "").lower()
        if "timeout" in s:
            timeout_flag = True
        _emit_routing_debug(
            {
                "agent": agent_name,
                "rule": rule,
                "latency_ms": elapsed_ms,
                "timeout_like": timeout_flag,
                "error": error,
            }
        )


def route_message(text: str) -> str:
    """
    Deterministic low-latency router:
    1) Explicit command/tool patterns first (highest precision)
    2) Heuristic intent detection next
    3) General chat fallback (OllamaChatAgent)
    """
    t = text.strip()
    tl = t.lower()

    # 1) Explicit command/tool patterns first
    if _looks_like_tool_call(t):
        from agents.specialty_tool_agent import ToolRouterAgent
        return _run_with_meta("ToolRouterAgent", "explicit:tool_call", lambda: ToolRouterAgent().run(t))

    if tl.startswith("/ingest") or tl.startswith("/ask "):
        from agents.specialty_txtbot_agent import TxtBotAgent
        return _run_with_meta("TxtBotAgent", "explicit:txtbot", lambda: TxtBotAgent().run(t))

    if tl.startswith("/web_search") or tl.startswith("/url_scrape") or tl.startswith("/ddg") or tl.startswith("/duckduckgo"):
        from agents.specialty_web_agent import WebAgent
        return _run_with_meta("WebAgent", "explicit:web", lambda: WebAgent().run(t))

    if tl.startswith("/calculator") or tl.startswith("calculator "):
        from agents.specialty_tools_math_agent import MathAgent
        return _run_with_meta("MathAgent", "explicit:math", lambda: MathAgent().run(t))

    if tl.startswith("/file_read") or tl.startswith("/file_list"):
        from agents.specialty_tools_file_agent import FileAgent
        return _run_with_meta("FileAgent", "explicit:file", lambda: FileAgent().run(t))

    if tl.startswith("/weather"):
        from agents.specialty_tools_weather_agent import WeatherAgent
        return _run_with_meta("WeatherAgent", "explicit:weather", lambda: WeatherAgent().run(t))

    if tl.startswith("/wikipedia"):
        from agents.specialty_tools_wikipedia_agent import WikipediaAgent
        return _run_with_meta("WikipediaAgent", "explicit:wikipedia", lambda: WikipediaAgent().run(t))

    if tl.startswith("/code_"):
        from agents.specialty_tools_code_agent import CodeToolsAgent
        return _run_with_meta("CodeToolsAgent", "explicit:code_tools", lambda: CodeToolsAgent().run(t))

    if tl.startswith("/build"):
        from agents.specialty_build_agent import BuildAgent
        return _run_with_meta("BuildAgent", "explicit:build", lambda: BuildAgent().run(t))

    # 2) Heuristic intent routing (ordered from specific tools to broader coding)
    if _looks_like_pdf_task(t):
        from agents.specialty_txtbot_agent import TxtBotAgent
        return _run_with_meta("TxtBotAgent", "heuristic:pdf", lambda: TxtBotAgent().run(t))

    if _looks_like_web_task(t):
        from agents.specialty_web_agent import WebAgent
        return _run_with_meta("WebAgent", "heuristic:web", lambda: WebAgent().run(t))

    if _looks_like_math_task(t):
        from agents.specialty_tools_math_agent import MathAgent
        return _run_with_meta("MathAgent", "heuristic:math", lambda: MathAgent().run(t))

    if _looks_like_file_task(t):
        from agents.specialty_tools_file_agent import FileAgent
        return _run_with_meta("FileAgent", "heuristic:file", lambda: FileAgent().run(t))

    if _looks_like_weather_task(t):
        from agents.specialty_tools_weather_agent import WeatherAgent
        return _run_with_meta("WeatherAgent", "heuristic:weather", lambda: WeatherAgent().run(t))

    if _looks_like_wikipedia_task(t):
        from agents.specialty_tools_wikipedia_agent import WikipediaAgent
        return _run_with_meta("WikipediaAgent", "heuristic:wikipedia", lambda: WikipediaAgent().run(t))

    if _looks_like_code_tools_task(t):
        from agents.specialty_tools_code_agent import CodeToolsAgent
        return _run_with_meta("CodeToolsAgent", "heuristic:code_tools", lambda: CodeToolsAgent().run(t))

    if _looks_like_code_task(t):
        from agents.specialty_coding_agent import CodingAgent
        return _run_with_meta("CodingAgent", "heuristic:coding", lambda: CodingAgent().run(t))

    # 3) General conversation fallback
    from agents.specialty_ollama_chat_agent import OllamaChatAgent
    return _run_with_meta("OllamaChatAgent", "fallback:chat", lambda: OllamaChatAgent().run(t))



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

