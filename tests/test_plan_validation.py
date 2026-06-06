import json
from typing import Any

import pytest

from agents.capability_registry import CAPABILITIES
from agents.governor_agent import GovernorAgent
from agents.manager_agent import _validate_plan
from agents.planner_agent import ExecutionPlan, PlanStep
from agents.runtime_config import load_runtime_config


def _cfg(**overrides):
    cfg = load_runtime_config()
    data = {
        "ollama_url": cfg.ollama_url,
        "default_model": cfg.default_model,
        "routing_confidence_threshold": cfg.routing_confidence_threshold,
        "telemetry_path": cfg.telemetry_path,
        "manager_max_input_chars": cfg.manager_max_input_chars,
        "manager_allowlist": cfg.manager_allowlist,
        "manager_denylist": cfg.manager_denylist,
        "manager_enable_governor_hooks": cfg.manager_enable_governor_hooks,
        "manager_debug_sample_rate": cfg.manager_debug_sample_rate,
    }
    data.update(overrides)
    from dataclasses import dataclass, field

    @dataclass(frozen=True)
    class C:
        ollama_url: str
        default_model: str
        routing_confidence_threshold: float
        telemetry_path: str
        manager_max_input_chars: int
        manager_allowlist: tuple[str, ...]
        manager_denylist: tuple[str, ...]
        manager_enable_governor_hooks: bool
        manager_debug_sample_rate: float

    return C(**data)


def _plan(steps, goal="valid plan", **plan_flags):
    step_objs = []
    for i, step in enumerate(steps, 1):
        if isinstance(step, dict):
            step_objs.append(
                PlanStep(
                    step=i,
                    intent=step.get("intent", "do work"),
                    agent=step.get("agent", "OllamaChatAgent"),
                    tool=step.get("tool"),
                    args_hint=step.get("args_hint") or {},
                    success_criteria=step.get("success_criteria") or "done",
                )
            )
        else:
            step_objs.append(step)
    return ExecutionPlan(
        goal=goal,
        steps=step_objs,
        requires_paid_api=bool(plan_flags.get("requires_paid_api")),
        paid_tools=plan_flags.get("paid_tools", ()) or (),
        requires_network=bool(plan_flags.get("requires_network")),
        requires_file_write=bool(plan_flags.get("requires_file_write")),
    )


def test_valid_plan_passes():
    plan = _plan([{"agent": "OllamaChatAgent"}])
    ok, reason = _validate_plan(plan, _cfg())
    assert ok is True
    assert reason == "plan_valid"


def test_plan_missing_steps_fails():
    plan = _plan([], goal="empty steps")
    ok, reason = _validate_plan(plan, _cfg())
    assert ok is False
    assert reason == "plan_has_no_steps"


def test_plan_none_fails():
    ok, reason = _validate_plan(None, _cfg())
    assert ok is False
    assert reason == "plan_missing"


def test_plan_unknown_agent_fails():
    plan = _plan([{"agent": "GhostAgent"}])
    ok, reason = _validate_plan(plan, _cfg())
    assert ok is False
    assert "plan_uses_unknown_agents" in reason
    assert "GhostAgent" in reason


def test_plan_goal_too_long_fails():
    plan = _plan([{"agent": "OllamaChatAgent"}], goal="x" * 5000)
    ok, reason = _validate_plan(plan, _cfg(manager_max_input_chars=200))
    assert ok is False
    assert reason == "plan_goal_too_long"
