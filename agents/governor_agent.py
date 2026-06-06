from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict, field
from typing import Any, Literal


@dataclass(frozen=True)
class IntentContract:
    goal: str
    max_iterations: int = 5
    alignment_threshold: float = 0.7


PolicyAction = Literal["approve", "deny", "ask"]


@dataclass(frozen=True)
class PolicyDecision:
    action: PolicyAction
    reason: str
    blocked_tools: tuple[str, ...] = ()
    allowed_tools: tuple[str, ...] = ()


def _load_user_policy() -> dict[str, Any]:
    """Load user-settled approvals from env/config."""
    raw = os.getenv("OLLAMA_FLEET_POLICY", "")
    try:
        data = json.loads(raw) if raw else {}
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    return data


def _save_user_policy(data: dict[str, Any]) -> None:
    os.environ["OLLAMA_FLEET_POLICY"] = json.dumps(data, ensure_ascii=False)


def _default_policy() -> dict[str, Any]:
    return {
        "tiers": {
            "free": "approve",
            "network": "ask",  # web search, scraping
            "paid": "deny",    # external paid APIs
        },
        "remember_for_session": True,
        "approvals": {},
    }


def _resolve_tier_action(tier: str | None, policy: dict[str, Any]) -> PolicyAction:
    if tier is None:
        return "approve"
    tier_action = policy.get("tiers", {}).get(tier)
    if tier_action in ("approve", "deny", "ask"):
        return tier_action
    return "approve"


def _tier_for_tool(tool_name: str | None) -> str | None:
    if tool_name is None:
        return "free"
    # These are known network/paid tools; adjust as you add more.
    paid_tools = {"web_search", "url_scrape", "weather", "wikipedia"}
    if tool_name in paid_tools:
        return "network"
    return "free"


class GovernorAgent:
    """
    Governing agent for long-loop build tasks and cost-policy enforcement.
    Owns intent, decides continue/replan/stop, and gates paid/network tool use.
    """

    def __init__(self, contract: IntentContract, policy: dict[str, Any] | None = None):
        self.contract = contract
        self.policy = policy or self._load_default_policy()

    @staticmethod
    def _load_default_policy() -> dict[str, Any]:
        return {
            "tiers": {
                "free": "approve",
                "network": "ask",
                "paid": "deny",
            },
            "remember_for_session": True,
            "approvals": {},
            "always_approve_free": True,
        }

    @staticmethod
    def load_policy() -> dict[str, Any]:
        raw = os.getenv("OLLAMA_FLEET_POLICY", "")
        try:
            data = json.loads(raw) if raw else {}
        except Exception:
            data = {}
        if not isinstance(data, dict):
            data = {}
        if not data:
            data = GovernorAgent._load_default_policy()
        return data

    @staticmethod
    def save_policy(policy: dict[str, Any]) -> None:
        os.environ["OLLAMA_FLEET_POLICY"] = json.dumps(policy, ensure_ascii=False)

    @staticmethod
    def tier_for_tool(tool_name: str | None) -> str:
        if tool_name is None:
            return "free"
        paid_tools = {"web_search", "url_scrape", "weather", "wikipedia"}
        if tool_name in paid_tools:
            return "network"
        return "free"

    def decide_plan(self, plan: Any) -> dict[str, Any]:
        policy = self.policy
        paid_tools = tuple(plan.paid_tools or ())

        # fast path: only free tools
        if not plan.requires_paid_api and not bool(plan.requires_network):
            return {"ok": True, "blocked_tools": [], "reason": "plan_uses_only_local_tools"}

        # classify tiers and actions
        tier_actions: dict[str, str] = {}
        for tool in paid_tools:
            tier = self.tier_for_tool(tool)
            tier_actions[tier] = policy.get("tiers", {}).get(tier, "approve")
        if bool(plan.requires_network):
            tier_actions["network"] = policy.get("tiers", {}).get("network", "ask")

        if not tier_actions:
            return {"ok": True, "blocked_tools": [], "reason": "no_external_tools_needed"}

        # cached session approval for exact goal
        approvals = {**policy.get("approvals", {})}
        key = "goal:" + (plan.goal or "")
        if key in approvals and approvals[key].get("action") == "approve":
            return {"ok": True, "blocked_tools": [], "reason": "cached_session_approval"}

        if any(v == "deny" for v in tier_actions.values()):
            blocked = tuple({t for t in paid_tools if self.tier_for_tool(t) in {"network", "paid"}})
            return {"ok": False, "blocked_tools": blocked, "reason": "blocked_by_cost_policy", "tier_actions": tier_actions}

        if all(v == "approve" for v in tier_actions.values()):
            allowed = tuple(dict.fromkeys(paid_tools))
            return {"ok": True, "blocked_tools": [], "reason": "all_tiers_approved", "allowed_tools": allowed}

        # mixed / ask
        ask_tools = tuple({t for t in paid_tools if tier_actions.get(self.tier_for_tool(t)) == "ask"})
        return {
            "ok": "ask",
            "blocked_tools": [],
            "reason": "mixed_or_unknown_cost_tier",
            "ask_tools": ask_tools,
            "tier_actions": tier_actions,
            "session_approval_key": key,
        }

    def approve_goal(self, goal: str) -> None:
        policy = dict(self.policy)
        approvals = {**policy.get("approvals", {})}
        approvals["goal:" + goal] = {"action": "approve"}
        policy["approvals"] = approvals
        self.policy = policy
        self.save_policy(policy)

    def bootstrap_plan(self) -> dict:
        return {
            "goal": self.contract.goal,
            "steps": [
                "Prepare sandbox run inputs",
                "Execute bounded task iteration",
                "Verify alignment and quality gates",
                "Summarize and checkpoint",
            ],
        }

    def score_alignment(self, worker_summary: str) -> float:
        ws = (worker_summary or "").lower()
        goal_tokens = [t for t in self.contract.goal.lower().split() if len(t) > 3]
        if not goal_tokens:
            return 0.8
        hits = sum(1 for tok in goal_tokens if tok in ws)
        return min(1.0, hits / max(1, len(goal_tokens)))

    def decide(self, iteration: int, worker_summary: str, verifier_ok: bool) -> dict:
        score = self.score_alignment(worker_summary)
        if iteration >= self.contract.max_iterations:
            action = "stop"
            reason = "max_iterations_reached"
        elif not verifier_ok:
            action = "replan"
            reason = "verifier_failed"
        elif score < self.contract.alignment_threshold:
            action = "replan"
            reason = "low_alignment"
        else:
            action = "continue"
            reason = "aligned_and_verified"
        return {"action": action, "reason": reason, "alignment_score": round(score, 3)}

    def to_json(self) -> str:
        return json.dumps(asdict(self.contract), ensure_ascii=False)
