from __future__ import annotations

import json
from dataclasses import dataclass, asdict


@dataclass
class IntentContract:
    goal: str
    max_iterations: int = 5
    alignment_threshold: float = 0.7


class GovernorAgent:
    """
    Governing agent for long-loop build tasks.
    Owns intent and decides continue/replan/stop.
    """

    def __init__(self, contract: IntentContract):
        self.contract = contract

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
