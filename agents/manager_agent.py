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
from typing import Any, Callable

from agents.capability_registry import CAPABILITIES
from agents.runtime_config import load_runtime_config
from agents.telemetry import emit_event, make_request_id

# Session-level chat history for OllamaChatAgent (shared across all route_message calls)
_chat_history = []
# Governor policy cache: reuse a single instance after first creation to preserve cfg updates.
_governor_instance = None

# Ensure repo root is on sys.path
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)


def _ensure_governor(cfg) -> Any:
    global _governor_instance
    try:
        from agents.governor_agent import GovernorAgent, IntentContract, PolicyDecision

        if _governor_instance is None:
            _governor_instance = GovernorAgent(IntentContract(goal="", max_iterations=1))
        else:
            # Sync policy from current cfg/env in case callers mutated it between turns.
            _governor_instance.policy = GovernorAgent.load_policy()
        _governor_instance.contract = IntentContract(goal="", max_iterations=_configured_max_iterations(cfg))
        return _governor_instance
    except Exception:
        return None


def _configured_max_iterations(cfg) -> int:
    try:
        return int(getattr(cfg, "manager_max_iterations", 5))
    except (TypeError, ValueError):
        return 5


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
    # Prefer explicit TxtBot commands first; otherwise avoid catching /file_read ...
    return (
        "/ingest" in t
        or "txtbot" in t
        or ("/ask" in t and ("pdf" in t or "document" in t))
    )


def _looks_like_code_task(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in [
        "debug", "fix", "patch", "error", "exception", "traceback", "code:", "refactor", "test"
    ])


def _looks_like_web_task(text: str) -> bool:
    t = text.lower()
    return any(
        name in t
        for name in [
            "/web_search",
            "/url_scrape",
            "/ddg",
            "/duckduckgo",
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
    return any(k in t for k in [
        "/code_read",
        "/code_write",
        "/code_search",
        "/code_explain",
        "/code_run",
        "code_search",
        "code_run",
        "code_read",
        "code_write",
    ])


def _emit_routing_debug(meta: dict) -> None:
    if os.getenv("MANAGER_DEBUG_ROUTING", "0") != "1":
        return
    try:
        print("[ROUTING_DEBUG]", json.dumps(meta, ensure_ascii=False))
    except Exception:
        print("[ROUTING_DEBUG]", repr(meta))


def _run_with_meta(agent_name: str, rule: str, run_fn: Callable[[], str], route_meta: dict | None = None) -> str:
    start = time.perf_counter()
    timeout_flag = False
    error = None
    response = ""
    request_id = make_request_id()
    cfg = load_runtime_config()
    try:
        response = run_fn()
    except Exception as e:
        error = str(e) or repr(e)
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        response = json.dumps({
            "agent": agent_name,
            "ok": False,
            "kind": "dispatch_error",
            "error": error,
            "request_id": request_id,
            "latency_ms": elapsed_ms,
        }, ensure_ascii=False)
    else:
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
    s = (response or "").lower()
    if "timeout" in s:
        timeout_flag = True
    if error is None:
        _emit_routing_debug(
            {
                "agent": agent_name,
                "rule": rule,
                "latency_ms": elapsed_ms,
                "timeout_like": timeout_flag,
                "error": error,
            }
        )
        emit_event(
            request_id=request_id,
            session_id=None,
            agent=agent_name,
            route_rule=rule,
            latency_ms=elapsed_ms,
            ok=True,
            error_kind="timeout_like" if timeout_flag else None,
            meta={
                "has_capability_entry": agent_name in CAPABILITIES,
                "telemetry_path": cfg.telemetry_path,
                **(route_meta or {}),
            },
        )
    else:
        try:
            _emit_routing_debug(
                {
                    "agent": agent_name,
                    "rule": rule,
                    "latency_ms": elapsed_ms,
                    "timeout_like": timeout_flag,
                    "error": error,
                }
            )
            emit_event(
                request_id=request_id,
                session_id=None,
                agent=agent_name,
                route_rule=rule,
                latency_ms=elapsed_ms,
                ok=False,
                error_kind="exception",
                meta={
                    "has_capability_entry": agent_name in CAPABILITIES,
                    "telemetry_path": cfg.telemetry_path,
                    **(route_meta or {}),
                },
            )
        except Exception:
            pass
    if isinstance(response, str):
        return response
    return str(response)


def _latency_rank(agent_name: str) -> int:
    cap = CAPABILITIES.get(agent_name)
    cls = getattr(cap, "latency_class", "medium") if cap else "medium"
    return {"fast": 0, "medium": 1, "slow": 2}.get(cls, 1)


def _clarification_message() -> str:
    lines = [
        "Please clarify your intent with one of the available commands / intents:",
    ]
    for cap in sorted(CAPABILITIES.values(), key=lambda x: x.agent_name):
        cmds = ", ".join(cap.commands) if cap.commands else "(none)"
        lines.append(f"  {cap.agent_name}: {cmds}")
    return "\n".join(lines)


def _heuristic_candidates(t: str) -> list[tuple[str, str, float]]:
    cands: list[tuple[str, str, float]] = []
    if _looks_like_pdf_task(t):
        cands.append(("TxtBotAgent", "heuristic:pdf", 0.78))
    if _looks_like_web_task(t):
        cands.append(("WebAgent", "heuristic:web", 0.74))
    if _looks_like_math_task(t):
        cands.append(("MathAgent", "heuristic:math", 0.82))
    if _looks_like_file_task(t):
        cands.append(("FileAgent", "heuristic:file", 0.82))
    if _looks_like_weather_task(t):
        cands.append(("WeatherAgent", "heuristic:weather", 0.80))
    if _looks_like_wikipedia_task(t):
        cands.append(("WikipediaAgent", "heuristic:wikipedia", 0.76))
    if _looks_like_code_tools_task(t):
        cands.append(("CodeToolsAgent", "heuristic:code_tools", 0.72))
    if _looks_like_code_task(t):
        cands.append(("CodingAgent", "heuristic:coding", 0.70))
    return cands


def _normalize_input_text(text: str) -> str:
    cfg = load_runtime_config()
    t = (text or "").strip()
    if len(t) > cfg.manager_max_input_chars:
        return t[: cfg.manager_max_input_chars]
    return t


def _is_route_allowed(agent_name: str, cfg) -> bool:
    allow = set(cfg.manager_allowlist or ())
    deny = set(cfg.manager_denylist or ())
    if allow and agent_name not in allow:
        return False
    if agent_name in deny:
        return False
    return True


def _validate_plan(plan: Any, cfg) -> tuple[bool, str]:
    if plan is None:
        return False, "plan_missing"

    goal = getattr(plan, "goal", "") or ""
    if len(goal) > getattr(cfg, "manager_max_input_chars", 4000):
        return False, "plan_goal_too_long"

    steps = getattr(plan, "steps", None) or []
    if not steps:
        return False, "plan_has_no_steps"

    invalid_agents = []
    for step in steps:
        if not getattr(step, "agent", None):
            invalid_agents.append(step)
            continue
        if step.agent not in CAPABILITIES:
            invalid_agents.append(step.agent)

    if invalid_agents:
        return False, f"plan_uses_unknown_agents:{invalid_agents}"

    return True, "plan_valid"


def _blocked_route_envelope(agent_name: str, reason: str, kind: str = "route_blocked") -> str:
    return json.dumps(
        {
            "agent": "ManagerAgent",
            "ok": False,
            "kind": kind,
            "target_agent": agent_name,
            "reason": reason,
        },
        ensure_ascii=False,
    )


def _governance_check(text: str, cfg) -> tuple[bool, str, dict]:
    """
    Optional governance hook:
    - disabled by default (fast path)
    - when enabled, use GovernorAgent alignment heuristic as a lightweight policy gate
    """
    if not getattr(cfg, "manager_enable_governor_hooks", False):
        return True, text, {"governor_enabled": False}

    try:
        from agents.governor_agent import GovernorAgent, IntentContract

        contract = IntentContract(goal=text, max_iterations=1, alignment_threshold=0.2)
        gov = GovernorAgent(contract)
        score = gov.score_alignment(text)
        # conservative gate: block effectively empty/low-signal input when governance is enabled
        if score < 0.05:
            return (
                False,
                text,
                {
                    "governor_enabled": True,
                    "governor_action": "deny",
                    "governor_reason": "low_signal_input",
                    "governor_alignment_score": round(score, 3),
                },
            )
        return (
            True,
            text,
            {
                "governor_enabled": True,
                "governor_action": "allow",
                "governor_reason": "aligned",
                "governor_alignment_score": round(score, 3),
            },
        )
    except Exception as e:
        # fail-open to avoid breaking chat path
        return True, text, {"governor_enabled": True, "governor_action": "fail_open", "governor_error": str(e)}


def _plan_governance_check(plan: Any, cfg) -> tuple[bool, str, dict]:
    """
    Governor gating for execution plans:
    - validate plan shape against capability registry and runtime limits
    - when governor hooks enabled, evaluate cost tiers for paid/network tools
    """
    try:
        from agents.governor_agent import GovernorAgent, IntentContract

        gov = _ensure_governor(cfg)
        if gov is None:
            return True, plan, {"plan_governor_enabled": False, "plan_governor_action": "skipped"}

        valid, validation_reason = _validate_plan(plan, cfg)
        if not valid:
            return False, plan, {
                "plan_governor_enabled": True,
                "plan_governor_action": "deny",
                "plan_governor_reason": validation_reason,
            }

        decision = gov.decide_plan(plan)
        if decision.get("ok") is True:
            return True, plan, {
                "plan_governor_enabled": True,
                "plan_governor_action": "approve",
                "plan_reason": decision.get("reason", "ok"),
            }
        if decision.get("ok") == "ask":
            return False, plan, {
                "plan_governor_enabled": True,
                "plan_governor_action": "ask",
                "plan_ask_tools": decision.get("ask_tools", ()),
                "plan_reason": decision.get("reason", "mixed_cost_tier"),
            }
        return False, plan, {
            "plan_governor_enabled": True,
            "plan_governor_action": "deny",
            "plan_blocked_tools": decision.get("blocked_tools", ()),
            "plan_reason": decision.get("reason", "blocked_by_cost_policy"),
        }
    except Exception as e:
        # fail-open keeps the existing path moving when planner/governor optional deps are missing
        return True, plan, {
            "plan_governor_enabled": True,
            "plan_governor_action": "fail_open",
            "plan_governor_error": str(e),
        }


def _dispatch_agent(agent_name: str, rule: str, t: str, history: list) -> str:
    if agent_name == "TxtBotAgent":
        from agents.specialty_txtbot_agent import TxtBotAgent
        return _run_with_meta("TxtBotAgent", rule, lambda: TxtBotAgent().run(t))
    if agent_name == "WebAgent":
        from agents.specialty_web_agent import WebAgent
        return _run_with_meta("WebAgent", rule, lambda: WebAgent().run(t))
    if agent_name == "MathAgent":
        from agents.specialty_tools_math_agent import MathAgent
        return _run_with_meta("MathAgent", rule, lambda: MathAgent().run(t))
    if agent_name == "FileAgent":
        from agents.specialty_tools_file_agent import FileAgent
        return _run_with_meta("FileAgent", rule, lambda: FileAgent().run(t))
    if agent_name == "WeatherAgent":
        from agents.specialty_tools_weather_agent import WeatherAgent
        return _run_with_meta("WeatherAgent", rule, lambda: WeatherAgent().run(t))
    if agent_name == "WikipediaAgent":
        from agents.specialty_tools_wikipedia_agent import WikipediaAgent
        return _run_with_meta("WikipediaAgent", rule, lambda: WikipediaAgent().run(t))
    if agent_name == "CodeToolsAgent":
        from agents.specialty_tools_code_agent import CodeToolsAgent
        return _run_with_meta("CodeToolsAgent", rule, lambda: CodeToolsAgent().run(t))
    if agent_name == "CodingAgent":
        from agents.specialty_coding_agent import CodingAgent
        return _run_with_meta("CodingAgent", rule, lambda: CodingAgent().run(t))

    # OllamaChatAgent gets the session history for continuity
    from agents.specialty_ollama_chat_agent import OllamaChatAgent
    agent = OllamaChatAgent(history=history)
    return _run_with_meta("OllamaChatAgent", "fallback:chat", lambda: agent.run(t))


def route_message(text: str) -> str:
    cfg = load_runtime_config()
    t = _normalize_input_text(text)
    resp: str | None = None

    gov_ok, t, gov_meta = _governance_check(t, cfg)
    if not gov_ok:
        resp = _run_with_meta(
            "ManagerAgent",
            "blocked:governance",
            lambda: _blocked_route_envelope(
                "route_selection", gov_meta.get("governor_reason", "denied"), "governance_blocked"
            ),
            {"selection_reason": "governance_block", **gov_meta},
        )
    else:
        tl = t.lower()

        if _looks_like_tool_call(t):
            if not _is_route_allowed("ToolRouterAgent", cfg):
                resp = _run_with_meta(
                    "ManagerAgent",
                    "blocked:tool_call",
                    lambda: _blocked_route_envelope(
                        "ToolRouterAgent", "blocked_by_allow_deny_policy"
                    ),
                    {"selected_agent": "ToolRouterAgent", "selection_reason": "blocked"},
                )
            else:
                from agents.specialty_tool_agent import ToolRouterAgent

                resp = _run_with_meta(
                    "ToolRouterAgent",
                    "explicit:tool_call",
                    lambda: ToolRouterAgent().run(t),
                    {"selected_agent": "ToolRouterAgent", "selection_reason": "explicit"},
                )
        elif tl.startswith("/ingest") or tl.startswith("/ask ") or tl.startswith("/guide") or tl.startswith("/chem") or tl.startswith("/dia") or tl.startswith("/checklist") or tl.startswith("/status") or tl.startswith("/clear"):
            from agents.specialty_txtbot_agent import TxtBotAgent

            resp = _run_with_meta(
                "TxtBotAgent", "explicit:txtbot", lambda: TxtBotAgent().run(t)
            )
        elif tl.startswith("/web_search") or tl.startswith("/url_scrape") or tl.startswith("/ddg") or tl.startswith("/duckduckgo"):
            from agents.specialty_web_agent import WebAgent

            resp = _run_with_meta(
                "WebAgent", "explicit:web", lambda: WebAgent().run(t)
            )
        elif tl.startswith("/calculator") or tl.startswith("calculator "):
            from agents.specialty_tools_math_agent import MathAgent

            resp = _run_with_meta(
                "MathAgent", "explicit:math", lambda: MathAgent().run(t)
            )
        elif tl.startswith("/file_read") or tl.startswith("/file_list"):
            from agents.specialty_tools_file_agent import FileAgent

            resp = _run_with_meta(
                "FileAgent", "explicit:file", lambda: FileAgent().run(t)
            )
        elif tl.startswith("/weather"):
            from agents.specialty_tools_weather_agent import WeatherAgent

            resp = _run_with_meta(
                "WeatherAgent", "explicit:weather", lambda: WeatherAgent().run(t)
            )
        elif tl.startswith("/wikipedia"):
            from agents.specialty_tools_wikipedia_agent import WikipediaAgent

            resp = _run_with_meta(
                "WikipediaAgent", "explicit:wikipedia", lambda: WikipediaAgent().run(t)
            )
        elif tl.startswith("/code_"):
            from agents.specialty_tools_code_agent import CodeToolsAgent

            resp = _run_with_meta(
                "CodeToolsAgent", "explicit:code_tools", lambda: CodeToolsAgent().run(t)
            )
        elif (
            tl.startswith("/build")
            or tl.startswith("/build_status")
            or tl.startswith("/build_logs")
            or tl.startswith("/build_stop")
            or tl.startswith("/kill")
            or tl.startswith("/jobs")
            or tl.startswith("/build_watch")
        ):
            from agents.specialty_build_agent import BuildAgent

            resp = _run_with_meta(
                "BuildAgent", "explicit:build", lambda: BuildAgent().run(t)
            )
        else:
            cands = _heuristic_candidates(t)
            if cands:
                cands.sort(key=lambda x: (-x[2], _latency_rank(x[0])))
                best_name, best_rule, best_conf = cands[0]
                threshold = cfg.routing_confidence_threshold
                base_meta = {
                    "confidence": round(best_conf, 4),
                    "candidate_count": len(cands),
                    "selected_agent": best_name,
                }
                if best_conf < threshold:
                    resp = _run_with_meta(
                        "OllamaChatAgent",
                        "clarify:low_confidence",
                        _clarification_message,
                        {**base_meta, "selection_reason": "below_threshold"},
                    )
                elif not _is_route_allowed(best_name, cfg):
                    resp = _run_with_meta(
                        "ManagerAgent",
                        "blocked:heuristic",
                        lambda: _blocked_route_envelope(
                            best_name, "blocked_by_allow_deny_policy"
                        ),
                        {**base_meta, "selection_reason": "blocked"},
                    )
                elif best_name not in CAPABILITIES:
                    resp = _run_with_meta(
                        "OllamaChatAgent",
                        "fallback:chat",
                        _clarification_message,
                        {
                            "selected_agent": "OllamaChatAgent",
                            "selection_reason": "unknown_heuristic_agent",
                            **base_meta,
                        },
                    )
                else:
                    resp = _dispatch_agent(best_name, best_rule, t, _chat_history)
            else:
                from agents.specialty_ollama_chat_agent import OllamaChatAgent

                agent = OllamaChatAgent(history=_chat_history)
                resp = _run_with_meta(
                    "OllamaChatAgent",
                    "fallback:chat",
                    lambda: agent.run(t),
                    {
                        "selected_agent": "OllamaChatAgent",
                        "selection_reason": "fallback_no_candidates",
                    },
                )

    # Persist turn for cross-message memory
    resp_str = resp if isinstance(resp, str) else json.dumps(resp, ensure_ascii=False)
    _chat_history.append({"role": "user", "content": text})
    _chat_history.append({"role": "assistant", "content": resp_str})
    if len(_chat_history) > 40:
        _chat_history[:] = _chat_history[-40:]
    return resp_str


def get_chat_history() -> list:
    """Get the current chat history."""
    return list(_chat_history)


def clear_chat_history():
    """Clear the chat history."""
    _chat_history.clear()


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
