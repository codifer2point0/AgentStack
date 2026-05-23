from __future__ import annotations

import os
import subprocess
import time
import uuid

from agents.build_orchestrator import BuildOrchestrator
from agents.response_utils import envelope


class BuildAgent:
    """
    Critical-path Docker sandbox build agent.

    Command:
      /build <goal text>
    """

    def __init__(self) -> None:
        self.default_image = os.getenv("BUILD_AGENT_IMAGE", "python:3.11-slim")
        self.default_timeout_sec = int(os.getenv("BUILD_AGENT_TIMEOUT_SEC", "1800"))
        self.max_timeout_sec = int(os.getenv("BUILD_AGENT_MAX_TIMEOUT_SEC", "7200"))

    def run(self, text: str) -> str:
        t = (text or "").strip()
        if not t.startswith("/build"):
            return envelope(
                agent="BuildAgent",
                ok=False,
                kind="invalid_command",
                message="Unsupported command. Use /build <goal>",
            )

        goal = t.split(" ", 1)[1].strip() if " " in t else ""
        if not goal:
            return envelope(
                agent="BuildAgent",
                ok=False,
                kind="missing_goal",
                message="Missing goal. Usage: /build <goal>",
            )

        docker_ok, docker_msg = self._check_docker()
        if not docker_ok:
            return envelope(
                agent="BuildAgent",
                ok=False,
                kind="docker_unavailable",
                message=f"Docker unavailable: {docker_msg}",
            )

        timeout_sec = min(self.default_timeout_sec, self.max_timeout_sec)
        started = time.time()
        try:
            orchestrator = BuildOrchestrator(
                goal=goal,
                image=self.default_image,
                timeout_sec=timeout_sec,
                max_iterations=3,
            )
            return orchestrator.run()
        except Exception as e:
            elapsed = round(time.time() - started, 2)
            return envelope(
                agent="BuildAgent",
                ok=False,
                kind="execution_error",
                message=f"Execution error: {e}",
                data={
                    "run_id": f"build-{uuid.uuid4().hex[:10]}",
                    "goal": goal,
                    "image": self.default_image,
                    "timeout_sec": timeout_sec,
                    "elapsed_sec": elapsed,
                },
            )

    def _check_docker(self) -> tuple[bool, str]:
        try:
            cp = subprocess.run(
                ["docker", "version", "--format", "{{.Server.Version}}"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if cp.returncode != 0:
                msg = (cp.stderr or cp.stdout or "docker version failed").strip()
                return False, msg
            return True, (cp.stdout or "").strip() or "ok"
        except Exception as e:
            return False, str(e)
