from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Optional

from agents.capability_registry import CAPABILITIES
from agents.manager_agent import route_message, get_chat_history, clear_chat_history

_HISTORY_PATH = Path("chat_history.simple.json")

_SEP = "─" * 38
_BRAND = "OllamaFleet"
_SEP = "─" * 38
_BRAND = "OllamaFleet"
_INTRO = "Management Agent CLI"
_SIDEBAR_WIDTH = 24

# ANSI helpers
_ANSI_RESET = "\x1b[0m"
_ANSI_BOLD = "\x1b[1m"
_ANSI_DIM = "\x1b[2m"
_ANSI_CYAN = "\x1b[36m"
_ANSI_GREEN = "\x1b[32m"
_ANSI_YELLOW = "\x1b[33m"
_ANSI_MAGENTA = "\x1b[35m"


def _use_color() -> bool:
    try:
        return sys.stdout.isatty()
    except Exception:
        return False


_C = _use_color()


def _c(text: str, color: str) -> str:
    if not _C:
        return text
    return f"{color}{text}{_ANSI_RESET}"


def _format_response(resp, plain: bool) -> str:
    if isinstance(resp, str):
        return resp
    if plain:
        try:
            return json.dumps(resp, ensure_ascii=False)
        except Exception:
            return str(resp)
    return json.dumps(resp, ensure_ascii=False, indent=2)


def _format_help_block(category: str, lines: list[str]) -> str:
    header = f" {category} ".center(_SEP, "─")
    rendered = [header]
    for line in lines:
        rendered.append(line)
    return "\n".join(rendered)


def _sidebar_text() -> str:
    rows = [
        f"Provider  : Nous Portal",
        f"Model     : {_BRAND}",
        f"Layout    : Compact",
    ]
    left = "\n".join(rows)
    left_width = max(len(line) for line in rows)
    if left_width < _SIDEBAR_WIDTH:
        left_width = _SIDEBAR_WIDTH
    box_top = "┌" + "─" * (left_width + 2) + "┐"
    box_bottom = "└" + "─" * (left_width + 2) + "┘"
    framed = [box_top]
    for row in rows:
        framed.append("│ " + row.ljust(left_width) + " │")
    framed.append(box_bottom)
    return "\n".join(framed)


def _intro_banner() -> str:
    border = "─" * 46

    sections = [
        f"┌{border}┐",
        f"│  O  l  l  a  m  a  F  l  e  e  t  │",
        f"│       Management Agent CLI         │",
        f"├{border}┤",
        "",
        "Quick commands",
        "  /help              Show commands and flags",
        "  /quit              Exit the session",
        "",
        "Prompt tips",
        "  /ingest <path>     Ingest a PDF or folder for grounded answers",
        "  /ask <question>    Ask a question about ingested docs",
        "",
        "Flags (startup only)",
        "  --once <message>   Run one message and exit",
        "  --stream           Stream token output",
        "  --plain            Raw output formatting",
        "  --debug-routing    Print routing telemetry",
        "  --show-latency     Show per-turn latency",
        f"└{border}┘",
    ]
    return "\n".join(sections)


def _prompt_coach(user_msg: str, response_text: str) -> str:
    msg = (user_msg or "").strip()
    m = msg.lower()

    # Don't coach explicit command usage.
    if msg.startswith("/"):
        return ""

    # Trigger coaching on empty/weak responses.
    weak = (not response_text) or (not response_text.strip())
    pdf_like = any(k in m for k in ["manual", "pdf", "document", "john deere", "oil", "spec", "model"])
    if weak or pdf_like:
        return (
            "\nHint: for grounded PDF answers, use explicit commands:\n"
            "  1) /ingest <pdf-or-folder-path>\n"
            "  2) /ask <your question>\n"
            "Examples:\n"
            "  /ask what oil does the john deere 210 take?\n"
            "  /ask what are the service intervals?\n"
        )

    return ""


def _prompt_help(message: str) -> str:
    lines: list[str] = []

    lines.append("- Session")
    lines.append("  /help          Show this help")
    lines.append("  /quit          Exit")
    lines.append("  /clear         Clear chat history")
    lines.append("  /history       Show chat history")
    lines.append("")

    lines.append("- Flags (startup only)")
    lines.append('  --once "msg"   Run one query and exit')
    lines.append("  --stream       Stream tokens for chat and /ask")
    lines.append("  --plain        Plain output formatting")
    lines.append("  --debug-routing       Print routing telemetry")
    lines.append("  --show-latency        Show per-turn latency")
    lines.append("")

    lines.append("- Tools & Skills")
    for cap in sorted(CAPABILITIES.values(), key=lambda x: x.agent_name):
        cmds = ", ".join(cap.commands) if cap.commands else "(none)"
        lines.append(f"  {cap.agent_name}: {cmds}")
    lines.append("")

    lines.append("- Examples")
    lines.append("  /ingest ./manuals")
    lines.append('  /ask what oil does the john deere 210 take?')
    lines.append("  /calculator (12 + 8) / 4")
    lines.append('  /weather "Des Moines"')
    lines.append("  /web_search transformers architecture")
    lines.append("  /build add retry to build runner")

    return "\n".join(lines)

def _handle_once(message: str, show_latency: bool, plain: bool, stream: bool = False) -> int:
    if not message or not message.strip():
        print("Error: --once message cannot be empty.")
        return 2

    start = time.perf_counter()
    try:
        # Streaming in --once mode is only supported for plain chat and /ask.
        if stream and message.strip().lower().startswith("/ask "):
            from TxtBot.txtbot import TxtBot
            q = message.split(" ", 1)[1].strip() if " " in message else ""
            bot = TxtBot()
            resp = bot.ask(q, stream=True, on_chunk=lambda c: print(c, end="", flush=True))
            print()
        elif stream and not message.strip().startswith("/"):
            from agents.specialty_ollama_chat_agent import OllamaChatAgent
            agent = OllamaChatAgent()
            resp = agent.run(message, stream=True, on_chunk=lambda c: print(c, end="", flush=True))
            print()
        else:
            resp = route_message(message)
    except Exception as e:
        print(f"Error: {e}")
        return 1

    elapsed_ms = (time.perf_counter() - start) * 1000.0
    rendered = _format_response(resp, plain=plain)
    print(rendered)
    hint = _prompt_coach(message, rendered if isinstance(rendered, str) else str(rendered))
    if hint:
        print(hint)
    if show_latency:
        print(f"[latency_ms] {elapsed_ms:.2f}")
    return 0


def run_cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="management_cli",
        description="Management agent CLI with specialty routing.",
    )
    parser.add_argument(
        "--once",
        metavar="MESSAGE",
        help="Run one non-interactive message and exit.",
    )
    parser.add_argument(
        "--debug-routing",
        action="store_true",
        help="Enable manager routing debug mode (sets MANAGER_DEBUG_ROUTING=1).",
    )
    parser.add_argument(
        "--show-latency",
        action="store_true",
        help="Display per-request latency in milliseconds.",
    )
    parser.add_argument(
        "--plain",
        action="store_true",
        help="Use plain output formatting.",
    )
    parser.add_argument(
        "--stream",
        action="store_true",
        help="Enable token streaming for chat and /ask flows where supported.",
    )

    args = parser.parse_args(argv)

    if args.debug_routing:
        os.environ["MANAGER_DEBUG_ROUTING"] = "1"

    if args.once is not None:
        return _handle_once(args.once, show_latency=args.show_latency, plain=args.plain, stream=args.stream)

    print(_intro_banner(), flush=True)
    while True:
        try:
            raw = input("You ▸ " ).strip()
            msg = raw if raw is not None else ""
            if not msg:
                continue

            if msg in {"/quit", "/exit", "quit", "exit"}:
                print("Bye.", flush=True)
                return 0

            if msg == "/help":
                print(_prompt_help(msg), flush=True)
                continue

            if msg == "/clear":
                clear_chat_history()
                try:
                    if _HISTORY_PATH.exists():
                        _HISTORY_PATH.write_text("[]", encoding="utf-8")
                except Exception:
                    pass
                print("Chat history cleared.", flush=True)
                continue

            if msg == "/history":
                hist = get_chat_history()
                if not hist:
                    try:
                        if _HISTORY_PATH.exists():
                            hist = json.loads(_HISTORY_PATH.read_text(encoding="utf-8") or "[]")
                    except Exception:
                        hist = []
                for i, m in enumerate(hist[-20:], 1):
                    print(f"{i}. {m.get('role', '?')}: {m.get('content', '')}")
                continue

            start = time.perf_counter()
            try:
                if args.stream and msg.lower().startswith("/ask "):
                    from TxtBot.txtbot import TxtBot
                    q = msg.split(" ", 1)[1].strip() if " " in msg else ""
                    bot = TxtBot()
                    print("Agent:", end=" ", flush=True)
                    resp = bot.ask(q, stream=True, on_chunk=lambda c: print(c, end="", flush=True))
                    print()
                elif args.stream and not msg.startswith("/"):
                    from agents.specialty_ollama_chat_agent import OllamaChatAgent
                    agent = OllamaChatAgent()
                    print("Agent:", end=" ", flush=True)
                    resp = agent.run(msg, stream=True, on_chunk=lambda c: print(c, end="", flush=True))
                    print()
                else:
                    resp = route_message(msg)
            except Exception as e:
                print(f"Error: {e}")
                continue

            elapsed_ms = (time.perf_counter() - start) * 1000.0
            rendered = _format_response(resp, plain=args.plain)
            if not args.stream or msg.startswith("/"):
                print("Agent:", rendered)
            hint = _prompt_coach(msg, rendered if isinstance(rendered, str) else str(rendered))
            if hint:
                print(hint)
            if args.show_latency:
                print(f"[latency_ms] {elapsed_ms:.2f}")

        except KeyboardInterrupt:
            return 0
        except EOFError:
            return 0
        except Exception as e:
            print(f"Error: {e}")


def main() -> None:
    raise SystemExit(run_cli())


if __name__ == "__main__":
    main()
