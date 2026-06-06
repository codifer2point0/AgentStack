from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any

from agents.runtime_config import load_runtime_config


@dataclass(frozen=True)
class PlanStep:
    step: int
    intent: str
    agent: str
    tool: str | None = None
    args_hint: dict[str, Any] = field(default_factory=dict)
    success_criteria: str = ""


@dataclass(frozen=True)
class ExecutionPlan:
    goal: str
    steps: list[PlanStep]
    requires_paid_api: bool = False
    paid_tools: tuple[str, ...] = ()
    requires_network: bool = False
    requires_file_write: bool = False


# Keywords that suggest multi-step work
_MULTI_STEP_KEYWORDS = (
    "build", "implement", "create", "fix all", "refactor",
    "write tests", "add feature", "migrate", "deploy",
    "analyze and", "research and", "plan and",
)


def _looks_like_multi_step(text: str) -> bool:
    tl = text.lower()
    return any(k in tl for k in _MULTI_STEP_KEYWORDS)


def _extract_goal(text: str) -> str:
    cfg = load_runtime_config()
    t = (text or "").strip()
    if len(t) > cfg.manager_max_input_chars:
        t = t[: cfg.manager_max_input_chars]
    return t


def _available_tools_summary() -> str:
    try:
        from tools import get_available_tools
        return get_available_tools()
    except Exception:
        return "tool registry unavailable"


def build_planner_prompt(goal: str, history: list[dict] | None = None) -> str:
    history_section = ""
    if history:
        last = history[-8:]
        lines = []
        for m in last:
            role = m.get("role", "user")
            content = (m.get("content") or "")[:300]
            lines.append(f"{role}: {content}")
        history_section = "\nRecent context:\n" + "\n".join(lines)

    tools = _available_tools_summary()
    return (
        "You are the Planner for OllamaFleet.\n"
        "Given a user goal, produce a short execution plan.\n"
        "Return ONLY valid JSON, no commentary.\n\n"
        "JSON schema:\n"
        "{\n"
        '  "goal": string,\n'
        '  "steps": [\n'
        "    {\n"
        '      "step": 1,\n'
        '      "intent": "what this step accomplishes",\n'
        '      "agent": "OllamaChatAgent|TxtBotAgent|WebAgent|CodingAgent|ToolRouterAgent|MathAgent|FileAgent|WeatherAgent|WikipediaAgent|CodeToolsAgent",\n'
        '      "tool": "tool_name or null",\n'
        '      "args_hint": {},\n'
        '      "success_criteria": "how to know this step is done"\n'
        "    }\n"
        "  ],\n"
        '  "requires_paid_api": false,\n'
        '  "paid_tools": [],\n'
        '  "requires_network": false,\n'
        '  "requires_file_write": false\n'
        "}\n\n"
        f"User goal:\n{goal}\n\n"
        f"Available tools:\n{tools}\n\n"
        f"{history_section}\n\n"
        "Return the JSON plan now."
    )


def parse_planner_output(text: str) -> ExecutionPlan | None:
    try:
        data = json.loads(text)
    except Exception:
        return None

    if not isinstance(data, dict) or "steps" not in data:
        return None

    raw_steps = data.get("steps") or []
    if not isinstance(raw_steps, list):
        return None

    steps: list[PlanStep] = []
    for i, s in enumerate(raw_steps, 1):
        if not isinstance(s, dict):
            continue
        steps.append(
            PlanStep(
                step=i,
                intent=str(s.get("intent") or ""),
                agent=str(s.get("agent") or "OllamaChatAgent"),
                tool=s.get("tool") or None,
                args_hint=s.get("args_hint") or {},
                success_criteria=str(s.get("success_criteria") or ""),
            )
        )

    if not steps:
        return None

    paid = [s.tool for s in steps if _tool_is_paid(s.tool)]
    return ExecutionPlan(
        goal=str(data.get("goal") or ""),
        steps=steps,
        requires_paid_api=bool(data.get("requires_paid_api")) or bool(paid),
        paid_tools=tuple(dict.fromkeys(paid)),
        requires_network=bool(data.get("requires_network")),
        requires_file_write=bool(data.get("requires_file_write")),
    )


_PAID_TOOLS: set[str] = set()


def _tool_is_paid(tool_name: str | None) -> bool:
    if tool_name is None:
        return False
    return tool_name in _PAID_TOOLS


def configure_paid_tools(*names: str) -> None:
    _PAID_TOOLS.clear()
    for n in names:
        if n:
            _PAID_TOOLS.add(n)


class PlannerAgent:
    def __init__(self, llm_call, history: list[dict] | None = None):
        self._llm = llm_call
        self._history = history or []

    def plan(self, text: str) -> ExecutionPlan | None:
        goal = _extract_goal(text)
        prompt = build_planner_prompt(goal, self._history)
        raw = self._llm(prompt)
        plan = parse_planner_output(raw)
        if plan is None:
            return None
        return plan

    def format_plan(self, plan: ExecutionPlan) -> str:
        lines = [f"Plan: {plan.goal}", ""]
        for s in plan.steps:
            tool = f" via {s.tool}" if s.tool else ""
            lines.append(f"  {s.step}. {s.intent} [{s.agent}{tool}]")
            if s.success_criteria:
                lines.append(f"     success: {s.success_criteria}")
        return "\n".join(lines)
