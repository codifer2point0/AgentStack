from __future__ import annotations

import time

from agents.governor_agent import GovernorAgent, IntentContract
from agents.executor_agent import ExecutorAgent
from agents.response_utils import envelope
from agents.verifier_agent import VerifierAgent


class BuildOrchestrator:
    """
    Governor + Executor + Verifier loop (critical-path).
    """

    def __init__(self, *, goal: str, image: str, timeout_sec: int, max_iterations: int = 3):
        self.contract = IntentContract(goal=goal, max_iterations=max_iterations, alignment_threshold=0.5)
        self.governor = GovernorAgent(self.contract)
        self.executor = ExecutorAgent(image=image, timeout_sec=timeout_sec)
        self.verifier = VerifierAgent()

    def run(self) -> str:
        plan = self.governor.bootstrap_plan()
        history = []
        final_decision = {"action": "stop", "reason": "not_started", "alignment_score": 0.0}
        started = time.time()

        for i in range(1, self.contract.max_iterations + 1):
            iteration_result = self.executor.run_iteration(self.contract.goal, i)
            verify = self.verifier.verify(iteration_result)
            summary = iteration_result.get("stdout", "") or iteration_result.get("stderr", "")
            decision = self.governor.decide(i, summary, verify.get("ok", False))

            history.append(
                {
                    "iteration": i,
                    "result": iteration_result,
                    "verify": verify,
                    "decision": decision,
                }
            )
            final_decision = decision
            if decision["action"] in {"stop", "replan"}:
                break

        payload = {
            "goal": self.contract.goal,
            "plan": plan,
            "elapsed_sec": round(time.time() - started, 2),
            "final_decision": final_decision,
            "history": history,
        }
        return envelope(
            agent="BuildOrchestrator",
            ok=True,
            kind="build_run_result",
            message="Build orchestration completed",
            data=payload,
        )
