from __future__ import annotations

import json
import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional


@dataclass
class BuildJob:
    job_id: str
    goal: str
    created_at: float
    status: str = "running"  # running|completed|failed|stopped
    started_at: float = field(default_factory=time.time)
    ended_at: Optional[float] = None
    result: Optional[str] = None
    error: Optional[str] = None
    logs: List[str] = field(default_factory=list)
    stop_event: threading.Event = field(default_factory=threading.Event)


class BuildRuntime:
    """
    In-process background build runtime with live logs and cooperative stop.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._jobs: Dict[str, BuildJob] = {}
        self._threads: Dict[str, threading.Thread] = {}
        self._latest_job_id: Optional[str] = None
        self._state_path = os.getenv("BUILD_RUNTIME_STATE_PATH", "logs/build_runtime_state.json")
        self._load_state()

    # -----------------------------
    # Job lifecycle
    # -----------------------------
    def start_job(self, goal: str, runner: Callable[[BuildJob, Callable[[str], None]], str]) -> BuildJob:
        job = BuildJob(job_id=f"build-{uuid.uuid4().hex[:10]}", goal=goal, created_at=time.time())
        with self._lock:
            self._jobs[job.job_id] = job
            self._latest_job_id = job.job_id

        def _target() -> None:
            self.append_log(job.job_id, f"[start] goal={goal}")
            try:
                result = runner(job, lambda msg: self.append_log(job.job_id, msg))
                with self._lock:
                    if job.stop_event.is_set() and job.status == "running":
                        job.status = "stopped"
                    elif job.status == "running":
                        job.status = "completed"
                    job.result = result
                    job.ended_at = time.time()
                self.append_log(job.job_id, f"[done] status={job.status}")
                self._save_state()
            except Exception as e:
                with self._lock:
                    job.status = "failed"
                    job.error = str(e)
                    job.ended_at = time.time()
                self.append_log(job.job_id, f"[error] {e}")
                self._save_state()

        th = threading.Thread(target=_target, name=f"build-runtime-{job.job_id}", daemon=True)
        with self._lock:
            self._threads[job.job_id] = th
        th.start()
        self._save_state()
        return job

    def latest_job_id(self) -> Optional[str]:
        with self._lock:
            return self._latest_job_id

    def resolve_job_id(self, requested: Optional[str]) -> Optional[str]:
        rid = (requested or "").strip()
        if not rid or rid == "latest":
            return self.latest_job_id()
        return rid

    def get_job(self, job_id: str) -> Optional[BuildJob]:
        with self._lock:
            return self._jobs.get(job_id)

    def stop_job(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return False
            job.stop_event.set()
            if job.status == "running":
                job.status = "stopped"
            self._save_state()
            return True

    def append_log(self, job_id: str, message: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            job.logs.append(f"{ts} {message}")
            if len(job.logs) > 2000:
                job.logs = job.logs[-2000:]

    def get_logs(self, job_id: str, tail: int = 50) -> List[str]:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return []
            if tail <= 0:
                return list(job.logs)
            return job.logs[-tail:]

    def status_payload(self, job_id: str) -> Optional[dict]:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            elapsed = (job.ended_at or time.time()) - job.started_at
            return {
                "job_id": job.job_id,
                "goal": job.goal,
                "status": job.status,
                "elapsed_sec": round(elapsed, 2),
                "created_at": job.created_at,
                "started_at": job.started_at,
                "ended_at": job.ended_at,
                "error": job.error,
            }

    def list_jobs(self, limit: int = 20) -> List[dict]:
        with self._lock:
            jobs = sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)
            out: List[dict] = []
            for j in jobs[: max(1, limit)]:
                elapsed = (j.ended_at or time.time()) - j.started_at
                out.append(
                    {
                        "job_id": j.job_id,
                        "goal": j.goal,
                        "status": j.status,
                        "elapsed_sec": round(elapsed, 2),
                        "created_at": j.created_at,
                        "started_at": j.started_at,
                        "ended_at": j.ended_at,
                    }
                )
            return out

    # -----------------------------
    # Persistence helpers
    # -----------------------------
    def snapshot_path(self) -> str:
        return self._state_path

    def persist_snapshot(self, path: Optional[str] = None) -> dict:
        target = path or self._state_path
        os.makedirs(os.path.dirname(target), exist_ok=True)
        self._prune_state(target)
        with open(target, "w", encoding="utf-8") as f:
            json.dump(self._to_snapshot(), f, ensure_ascii=False, indent=2)
        return {"ok": True, "path": target, "job_count": len(self._jobs)}

    def load_snapshot(self, path: Optional[str] = None) -> dict:
        target = path or self._state_path
        if not os.path.exists(target):
            return {"ok": False, "reason": "missing", "path": target}
        try:
            with open(target, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            return {"ok": False, "reason": f"read_error: {e}", "path": target}

        loaded = 0
        for item in data.get("jobs", []):
            try:
                job = BuildJob(
                    job_id=item["job_id"],
                    goal=item.get("goal", ""),
                    created_at=float(item.get("created_at", time.time())),
                    status=item.get("status", "failed"),
                    started_at=float(item.get("started_at", time.time())),
                    ended_at=item.get("ended_at"),
                    result=item.get("result"),
                    error=item.get("error"),
                    logs=list(item.get("logs", [])),
                )
            except Exception:
                continue
            with self._lock:
                self._jobs[job.job_id] = job
                loaded += 1
        latest = data.get("latest_job_id")
        with self._lock:
            self._latest_job_id = latest if latest in self._jobs else (max(self._jobs, default=None))
        return {"ok": True, "path": target, "loaded": loaded}

    # -----------------------------
    # Internal serialization
    # -----------------------------
    def _to_snapshot(self) -> dict:
        return {
            "latest_job_id": self.latest_job_id(),
            "jobs": [
                {
                    "job_id": j.job_id,
                    "goal": j.goal,
                    "created_at": j.created_at,
                    "status": j.status,
                    "started_at": j.started_at,
                    "ended_at": j.ended_at,
                    "result": j.result,
                    "error": j.error,
                    "logs": j.logs[-500:],
                }
                for j in sorted(self._jobs.values(), key=lambda x: x.created_at)
            ],
        }

    def _prune_state(self, path: Optional[str] = None) -> None:
        max_jobs = 200
        max_log_lines = 200
        max_age_sec = 30 * 24 * 3600
        cutoff = time.time() - max_age_sec
        with self._lock:
            if len(self._jobs) > max_jobs:
                ordered = sorted(self._jobs.values(), key=lambda j: j.created_at)
                keep = ordered[-max_jobs:]
                drop_ids = {j.job_id for j in ordered[:-max_jobs]}
                self._jobs = {j.job_id: j for j in keep}
                if self._latest_job_id in drop_ids:
                    self._latest_job_id = max(self._jobs, default=None, key=lambda k: self._jobs[k].created_at)
            for job in self._jobs.values():
                if len(job.logs) > max_log_lines:
                    job.logs = job.logs[-max_log_lines:]
                if job.created_at < cutoff and job.status in {"completed", "failed", "stopped"}:
                    job.logs = []

    def _save_state(self) -> None:
        try:
            self.persist_snapshot(self._state_path)
        except Exception:
            # best-effort persistence; runtime should continue
            return

    def _load_state(self) -> None:
        try:
            if not os.path.exists(self._state_path):
                return
            with open(self._state_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            jobs = data.get("jobs", [])
            latest = data.get("latest_job_id")
            for item in jobs:
                job = BuildJob(
                    job_id=item["job_id"],
                    goal=item.get("goal", ""),
                    created_at=float(item.get("created_at", time.time())),
                    status=item.get("status", "failed"),
                    started_at=float(item.get("started_at", time.time())),
                    ended_at=item.get("ended_at"),
                    result=item.get("result"),
                    error=item.get("error"),
                    logs=list(item.get("logs", [])),
                )
                self._jobs[job.job_id] = job
            self._latest_job_id = latest if latest in self._jobs else (max(self._jobs, default=None))
        except Exception:
            return


RUNTIME = BuildRuntime()
