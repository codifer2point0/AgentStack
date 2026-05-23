from __future__ import annotations

import os
import sys
import time

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from agents.manager_agent import route_message

PROMPTS = [
    "/tools",
    "/web_search ollama manager agent",
    "/ddg python requests timeout",
    "/url_scrape https://example.com",
    "/calculator 2+2",
    "/file_list .",
    "/weather london",
    "/wikipedia Alan Turing",
    "/code_search route_message",
    "can you answer this pdf question from my document",
    "hello there",
]

if __name__ == "__main__":
    print("Routing smoke test")
    print("MANAGER_DEBUG_ROUTING =", os.getenv("MANAGER_DEBUG_ROUTING", "0"))
    for p in PROMPTS:
        t0 = time.perf_counter()
        try:
            out = route_message(p)
        except Exception as e:
            out = f"ERROR: {e}"
        dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        preview = (out or "").replace("\n", " | ")[:220]
        print(f"\nPROMPT: {p}")
        print(f"LATENCY_MS: {dt_ms}")
        print(f"OUTPUT: {preview}")
