from __future__ import annotations

import os
import subprocess
import time

from agents.build_orchestrator import BuildOrchestrator
from agents.build_runtime import RUNTIME
from agents.response_utils import envelope, normalize_text_response


class BuildAgent:
    """
    Background-capable Docker sandbox build agent.

    Commands:
      /build <goal text>
      /build_status [job_id|latest]
      /build_logs [job_id|latest] [tail]
      /build_stop [job_id|latest]
      /kill [job_id|latest]   (alias of /build_stop)
      /jobs [limit]
      /build_watch [job_id|latest] [timeout_sec] [interval_sec]
    """

    def __init__(self) -> None:
        self.default_image = os.getenv("BUILD_AGENT_IMAGE", "python:3.11-slim")
        self.default_timeout_sec = int(os.getenv("BUILD_AGENT_TIMEOUT_SEC", "1800"))
        self.max_timeout_sec = int(os.getenv("BUILD_AGENT_MAX_TIMEOUT_SEC", "7200"))
        self.docker_check_timeout_sec = int(os.getenv("BUILD_DOCKER_CHECK_TIMEOUT_SEC", "10"))
        self.allowed_images = [
            i.strip() for i in os.getenv("BUILD_ALLOWED_IMAGES", self.default_image).split(",") if i.strip()
        ]
        self.cpu_limit = os.getenv("BUILD_CPU_LIMIT", "1.0")
        self.memory_limit = os.getenv("BUILD_MEMORY_LIMIT", "1g")

    def run(self, text: str) -> str:
        t = (text or "").strip()
        tl = t.lower()

        if tl.startswith("/build_status"):
            return self._status_command(t)

        if tl.startswith("/build_logs"):
            return self._logs_command(t)

        if tl.startswith("/build_stop") or tl.startswith("/kill"):
            return self._stop_command(t)

        if tl.startswith("/jobs"):
            return self._jobs_command(t)

        if tl.startswith("/build_watch"):
            try:
                return self._watch_command(t)
            except Exception as e:
                return normalize_text_response(envelope(
                    agent="BuildAgent",
                    ok=False,
                    kind="watch_error",
                    message=f"watch failed ({e})",
                ))

        if tl.startswith("/build"):
            try:
                return self._start_command(t)
            except Exception as e:
                return normalize_text_response(envelope(
                    agent="BuildAgent",
                    ok=False,
                    kind="execution_error",
                    message=f"build start failed ({e})",
                ))

        return normalize_text_response(envelope(
            agent="BuildAgent",
            ok=False,
            kind="invalid_command",
            message="Unsupported command. Use /build, /build_status, /build_logs, /build_stop, /kill, /jobs, or /build_watch",
        ))

    def _start_command(self, text: str) -> str:
        goal = text.split(" ", 1)[1].strip() if " " in text else ""
        if not goal:
            return normalize_text_response(envelope(
                agent="BuildAgent",
                ok=False,
                kind="missing_goal",
                message="Missing goal. Usage: /build <goal>",
            ))

        if self.default_image not in self.allowed_images:
            return normalize_text_response(envelope(
                agent="BuildAgent",
                ok=False,
                kind="policy_blocked",
                message=f"Configured image is not allowed by policy: {self.default_image}",
            ))

        docker_ok, docker_msg = self._check_docker()
        if not docker_ok:
            return normalize_text_response(envelope(
                agent="BuildAgent",
                ok=False,
                kind="docker_unavailable",
                message=f"Docker unavailable: {docker_msg}",
            ))

        timeout_sec = min(self.default_timeout_sec, self.max_timeout_sec)

        def _runner(job, log):
            started = time.time()
            log(f"[orchestrator] started job_id={job.job_id}")
            orchestrator = BuildOrchestrator(
                goal=goal,
                image=self.default_image,
                timeout_sec=timeout_sec,
                max_iterations=3,
                stop_event=job.stop_event,
                progress_cb=log,
                allowed_images=self.allowed_images,
                cpu_limit=self.cpu_limit,
                memory_limit=self.memory_limit,
            )
            result = orchestrator.run()
            elapsed = round(time.time() - started, 2)
            log(f"[orchestrator] finished elapsed_sec={elapsed}")
            return result

        job = RUNTIME.start_job(goal=goal, runner=_runner)
        return normalize_text_response(envelope(
            agent="BuildAgent",
            ok=True,
            kind="build_started",
            message="Background build started",
            data={
                "job_id": job.job_id,
                "goal": goal,
                "status": job.status,
                "commands": {
                    "status": f"/build_status {job.job_id}",
                    "logs": f"/build_logs {job.job_id}",
                    "stop": f"/build_stop {job.job_id}",
                },
            },
        ))

    def _status_command(self, text: str) -> str:
        parts = text.split()
        req = parts[1] if len(parts) > 1 else "latest"
        job_id = RUNTIME.resolve_job_id(req)
        if not job_id:
            return normalize_text_response(envelope(agent="BuildAgent", ok=False, kind="not_found", message="No build jobs found."))
        payload = RUNTIME.status_payload(job_id)
        if not payload:
            return normalize_text_response(envelope(agent="BuildAgent", ok=False, kind="not_found", message=f"Unknown job_id: {job_id}"))
        return normalize_text_response(envelope(agent="BuildAgent", ok=True, kind="build_status", message="Build status", data=payload))

    def _logs_command(self, text: str) -> str:
        parts = text.split()
        req = parts[1] if len(parts) > 1 else "latest"
        tail = 50
        if len(parts) > 2:
            try:
                tail = max(1, int(parts[2]))
            except Exception:
                tail = 50

        job_id = RUNTIME.resolve_job_id(req)
        if not job_id:
            return normalize_text_response(envelope(agent="BuildAgent", ok=False, kind="not_found", message="No build jobs found."))
        logs = RUNTIME.get_logs(job_id, tail=tail)
        if logs is None:
            return normalize_text_response(envelope(agent="BuildAgent", ok=False, kind="not_found", message=f"Unknown job_id: {job_id}"))
        return normalize_text_response(envelope(
            agent="BuildAgent",
            ok=True,
            kind="build_logs",
            message="Build logs",
            data={"job_id": job_id, "tail": tail, "lines": logs},
        ))

    def _stop_command(self, text: str) -> str:
        parts = text.split()
        req = parts[1] if len(parts) > 1 else "latest"
        job_id = RUNTIME.resolve_job_id(req)
        if not job_id:
            return normalize_text_response(envelope(agent="BuildAgent", ok=False, kind="not_found", message="No build jobs found."))
        ok = RUNTIME.stop_job(job_id)
        if not ok:
            return normalize_text_response(envelope(agent="BuildAgent", ok=False, kind="not_found", message=f"Unknown job_id: {job_id}"))
        return normalize_text_response(envelope(
            agent="BuildAgent",
            ok=True,
            kind="build_stop_requested",
            message="Stop requested",
            data={"job_id": job_id},
        ))

    def _jobs_command(self, text: str) -> str:
        parts = text.split()
        limit = 20
        if len(parts) > 1:
            try:
                limit = max(1, min(200, int(parts[1])))
            except Exception:
                limit = 20
        rows = RUNTIME.list_jobs(limit=limit)
        return normalize_text_response(envelope(
            agent="BuildAgent",
            ok=True,
            kind="jobs_list",
            message="Build jobs",
            data={"count": len(rows), "limit": limit, "jobs": rows},
        ))

    def _watch_command(self, text: str) -> str:
        parts = text.split()
        req = parts[1] if len(parts) > 1 else "latest"
        timeout_sec = 60
        interval_sec = 2
        if len(parts) > 2:
            try:
                timeout_sec = max(1, min(3600, int(parts[2])))
            except Exception:
                timeout_sec = 60
        if len(parts) > 3:
            try:
                interval_sec = max(1, min(30, int(parts[3])))
            except Exception:
                interval_sec = 2

        job_id = RUNTIME.resolve_job_id(req)
        if not job_id:
            return normalize_text_response(envelope(agent="BuildAgent", ok=False, kind="not_found", message="No build jobs found."))

        started = time.time()
        snapshots = []
        last_status = None

        while time.time() - started <= timeout_sec:
            payload = RUNTIME.status_payload(job_id)
            if not payload:
                return normalize_text_response(envelope(agent="BuildAgent", ok=False, kind="not_found", message=f"Unknown job_id: {job_id}"))
            status = payload.get("status")
            if status != last_status:
                snapshots.append(
                    {
                        "ts": time.time(),
                        "status": status,
                        "elapsed_sec": payload.get("elapsed_sec"),
                    }
                )
                last_status = status
            if status in {"completed", "failed", "stopped"}:
                return normalize_text_response(envelope(
                    agent="BuildAgent",
                    ok=True,
                    kind="build_watch_done",
                    message="Build reached terminal state",
                    data={"job_id": job_id, "status": status, "snapshots": snapshots, "final": payload},
                ))
            time.sleep(interval_sec)

        payload = RUNTIME.status_payload(job_id)
        return normalize_text_response(envelope(
            agent="BuildAgent",
            ok=True,
            kind="build_watch_timeout",
            message="Watch timed out before terminal state",
            data={"job_id": job_id, "timeout_sec": timeout_sec, "interval_sec": interval_sec, "snapshots": snapshots, "last": payload},
        ))

    def _check_docker(self) -> tuple[bool, str]:
        try:
            cp = subprocess.run(
                ["docker", "version", "--format", "{{.Server.Version}}"],
                capture_output=True,
                text=True,
                timeout=self.docker_check_timeout_sec,
                check=False,
            )
            if cp.returncode != 0:
                msg = (cp.stderr or cp.stdout or "docker version failed").strip()
                return False, msg
            return True, (cp.stdout or "").strip() or "ok"
        except Exception as e:
            return False, str(e)
