from __future__ import annotations

"""CLI entrypoint for the management + specialty agents system."""

import argparse
import json
import os
import time

from agents.manager_agent import route_message


def _format_response(resp, plain: bool) -> str:
    if isinstance(resp, str):
        return resp
    if plain:
        try:
            return json.dumps(resp, ensure_ascii=False)
        except Exception:
            return str(resp)
    return json.dumps(resp, ensure_ascii=False, indent=2)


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


def _handle_once(message: str, show_latency: bool, plain: bool) -> int:
    if not message or not message.strip():
        print("Error: --once message cannot be empty.")
        return 2

    start = time.perf_counter()
    try:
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

    args = parser.parse_args(argv)

    if args.debug_routing:
        os.environ["MANAGER_DEBUG_ROUTING"] = "1"

    if args.once is not None:
        return _handle_once(args.once, show_latency=args.show_latency, plain=args.plain)

    print("=== Management Agent CLI ===")
    print("Type /help for help, /quit to exit.")

    while True:
        try:
            msg = input("You: ").strip()
            if not msg:
                continue

            if msg in {"/quit", "/exit", "quit", "exit"}:
                return 0

            if msg == "/help":
                print("Commands:")
                print("  /help                 Show this help")
                print("  /quit                 Exit")
                print("Flags (startup only):")
                print("  --once \"<message>\"     Run one query and exit")
                print("  --debug-routing       Enable routing debug env flag")
                print("  --show-latency        Show per-turn latency")
                print("  --plain               Plain output formatting")
                print("Prompt tips:")
                print("  /ingest <pdf-or-folder-path>")
                print("  /ask <question grounded in ingested PDFs>")
                continue

            start = time.perf_counter()
            try:
                resp = route_message(msg)
            except Exception as e:
                print(f"Error: {e}")
                continue

            elapsed_ms = (time.perf_counter() - start) * 1000.0
            rendered = _format_response(resp, plain=args.plain)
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
