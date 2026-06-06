import json
import threading
import time

import agents.specialty_build_agent as build_mod
from agents.build_runtime import BuildRuntime


class DummyRuntime:
    def __init__(self):
        self._latest = None
        self.jobs = {}
        self.logs = {}

    def start_job(self, goal, runner):
        class Job:
            pass

        job = Job()
        job.job_id = "build-test-1"
        job.goal = goal
        job.status = "running"
        self.jobs[job.job_id] = {"status": "running", "goal": goal, "created_at": time.time(), "started_at": time.time(), "ended_at": None, "error": None}
        self._latest = job.job_id
        self.logs[job.job_id] = []
        return job

    def resolve_job_id(self, requested):
        if not requested or requested == "latest":
            return self._latest
        return requested

    def status_payload(self, job_id):
        j = self.jobs.get(job_id)
        if not j:
            return None
        elapsed = (j["ended_at"] or time.time()) - j["started_at"]
        return {
            "job_id": job_id,
            "goal": j["goal"],
            "status": j["status"],
            "elapsed_sec": round(elapsed, 2),
            "created_at": j["created_at"],
            "started_at": j["started_at"],
            "ended_at": j["ended_at"],
            "error": j["error"],
        }

    def get_logs(self, job_id, tail=50):
        return self.logs.get(job_id, [])[-tail:]

    def stop_job(self, job_id):
        if job_id not in self.jobs:
            return False
        self.jobs[job_id]["status"] = "stopped"
        self.jobs[job_id]["ended_at"] = time.time()
        return True

    def list_jobs(self, limit=20):
        out = []
        for jid, j in self.jobs.items():
            elapsed = (j["ended_at"] or time.time()) - j["started_at"]
            out.append(
                {
                    "job_id": jid,
                    "goal": j["goal"],
                    "status": j["status"],
                    "elapsed_sec": round(elapsed, 2),
                    "created_at": j["created_at"],
                    "ended_at": j["ended_at"],
                }
            )
        return out[:limit]


def test_build_agent_jobs_command(monkeypatch):
    rt = DummyRuntime()
    monkeypatch.setattr(build_mod, "RUNTIME", rt)
    out = build_mod.BuildAgent().run("/jobs")
    data = json.loads(out)
    assert data["ok"] is True
    assert data["kind"] == "jobs_list"


def test_build_agent_watch_not_found(monkeypatch):
    rt = DummyRuntime()
    monkeypatch.setattr(build_mod, "RUNTIME", rt)
    out = build_mod.BuildAgent().run("/build_watch latest 1 1")
    data = json.loads(out)
    assert data["ok"] is False
    assert data["kind"] == "not_found"


def test_build_agent_watch_timeout(monkeypatch):
    rt = DummyRuntime()
    rt._latest = "build-a"
    rt.jobs["build-a"] = {
        "status": "running",
        "goal": "g",
        "created_at": time.time(),
        "started_at": time.time(),
        "ended_at": None,
        "error": None,
    }
    monkeypatch.setattr(build_mod, "RUNTIME", rt)
    out = build_mod.BuildAgent().run("/build_watch latest 1 1")
    data = json.loads(out)
    assert data["ok"] is True
    assert data["kind"] in {"build_watch_timeout", "build_watch_done"}


def test_build_agent_watch_done(monkeypatch):
    rt = DummyRuntime()
    rt._latest = "build-b"
    rt.jobs["build-b"] = {
        "status": "running",
        "goal": "g",
        "created_at": time.time(),
        "started_at": time.time(),
        "ended_at": None,
        "error": None,
    }

    def complete_job():
        time.sleep(0.2)
        rt.jobs["build-b"]["status"] = "completed"
        rt.jobs["build-b"]["ended_at"] = time.time()

    th = threading.Thread(target=complete_job, daemon=True)
    th.start()

    monkeypatch.setattr(build_mod, "RUNTIME", rt)
    out = build_mod.BuildAgent().run("/build_watch latest 3 1")
    data = json.loads(out)
    assert data["ok"] is True
    assert data["kind"] == "build_watch_done"


def test_build_runtime_list_and_persist(tmp_path, monkeypatch):
    state_file = tmp_path / "state.json"
    monkeypatch.setenv("BUILD_RUNTIME_STATE_PATH", str(state_file))
    rt = BuildRuntime()

    def runner(job, log):
        log("x")
        return "ok"

    job = rt.start_job("goal-1", runner)
    time.sleep(0.2)
    rows = rt.list_jobs(limit=10)
    assert any(r["job_id"] == job.job_id for r in rows)

    rt2 = BuildRuntime()
    assert rt2.latest_job_id() is not None


def test_build_runtime_high_concurrency_churn(tmp_path, monkeypatch):
    state_file = tmp_path / "state_concurrency.json"
    monkeypatch.setenv("BUILD_RUNTIME_STATE_PATH", str(state_file))
    rt = BuildRuntime()

    def mk_runner(i):
        def _runner(job, log):
            log(f"start-{i}")
            time.sleep(0.02)
            if i % 5 == 0:
                raise RuntimeError(f"fail-{i}")
            log(f"done-{i}")
            return f"ok-{i}"
        return _runner

    jobs = [rt.start_job(f"goal-{i}", mk_runner(i)) for i in range(25)]
    for _ in range(100):
        statuses = [rt.status_payload(j.job_id)["status"] for j in jobs if rt.status_payload(j.job_id)]
        if statuses and all(s in {"completed", "failed", "stopped"} for s in statuses):
            break
        time.sleep(0.03)

    rows = rt.list_jobs(limit=50)
    assert len(rows) >= 25
    status_set = {r["status"] for r in rows}
    assert "completed" in status_set
    assert "failed" in status_set


def test_build_watch_handles_runtime_transitions(monkeypatch):
    rt = DummyRuntime()
    rt._latest = "build-c"
    rt.jobs["build-c"] = {
        "status": "running",
        "goal": "g",
        "created_at": time.time(),
        "started_at": time.time(),
        "ended_at": None,
        "error": None,
    }

    def evolve():
        time.sleep(0.1)
        rt.jobs["build-c"]["status"] = "running"
        time.sleep(0.1)
        rt.jobs["build-c"]["status"] = "completed"
        rt.jobs["build-c"]["ended_at"] = time.time()

    threading.Thread(target=evolve, daemon=True).start()
    monkeypatch.setattr(build_mod, "RUNTIME", rt)
    out = build_mod.BuildAgent().run("/build_watch latest 3 1")
    data = json.loads(out)
    assert data["ok"] is True
    assert data["kind"] == "build_watch_done"
    assert data["data"]["status"] == "completed"


def test_build_agent_policy_blocks_disallowed_image(monkeypatch):
    monkeypatch.setenv("BUILD_AGENT_IMAGE", "python:3.11-slim")
    monkeypatch.setenv("BUILD_ALLOWED_IMAGES", "python:3.12-alpine")
    out = build_mod.BuildAgent().run("/build do work")
    data = json.loads(out)
    assert data["ok"] is False
    assert data["kind"] == "policy_blocked"
