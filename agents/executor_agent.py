from __future__ import annotations

import shlex
import subprocess
import time
import uuid


class ExecutorAgent:
    """
    Executes bounded work in a Docker container for one iteration.
    """

    def __init__(
        self,
        image: str,
        timeout_sec: int,
        *,
        allowed_images: list[str] | None = None,
        cpu_limit: str = "1.0",
        memory_limit: str = "1g",
    ):
        self.image = image
        self.timeout_sec = timeout_sec
        self.allowed_images = allowed_images or [image]
        self.cpu_limit = cpu_limit
        self.memory_limit = memory_limit

    def run_iteration(self, goal: str, iteration: int) -> dict:
        run_id = f"exec-{uuid.uuid4().hex[:10]}"
        started = time.time()
        cmd = self._docker_command(run_id=run_id, goal=goal, iteration=iteration)
        try:
            cp = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout_sec + 30,
                check=False,
            )
            elapsed = round(time.time() - started, 2)
            return {
                "run_id": run_id,
                "iteration": iteration,
                "returncode": cp.returncode,
                "stdout": (cp.stdout or "").strip(),
                "stderr": (cp.stderr or "").strip(),
                "elapsed_sec": elapsed,
            }
        except subprocess.TimeoutExpired:
            elapsed = round(time.time() - started, 2)
            return {
                "run_id": run_id,
                "iteration": iteration,
                "returncode": 124,
                "stdout": "",
                "stderr": "executor timeout",
                "elapsed_sec": elapsed,
            }

    def _docker_command(self, run_id: str, goal: str, iteration: int) -> list[str]:
        if self.image not in self.allowed_images:
            raise ValueError(f"Image not allowed by policy: {self.image}")
        safe_goal = shlex.quote(goal)
        script = (
            "python - <<'PY'\n"
            "import json, time\n"
            f"goal = {safe_goal}\n"
            f"iteration = {iteration}\n"
            "result = {\n"
            "  'status': 'ok',\n"
            "  'phase': 'executor_iteration',\n"
            "  'goal': goal,\n"
            "  'iteration': iteration,\n"
            "  'note': 'Replace with real tool-using loop execution',\n"
            "  'timestamp': time.time()\n"
            "}\n"
            "print(json.dumps(result))\n"
            "PY"
        )
        return [
            "docker", "run", "--rm",
            "--name", run_id,
            "--network", "none",
            "--cpus", str(self.cpu_limit),
            "--memory", str(self.memory_limit),
            self.image,
            "sh", "-lc", script,
        ]
