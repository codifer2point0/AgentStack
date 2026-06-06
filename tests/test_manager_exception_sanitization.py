from __future__ import annotations

import json
from pathlib import Path

import pytest

from agents.manager_agent import _run_with_meta
from agents.runtime_config import load_runtime_config


class BadAgent:
    def run(self, text: str) -> str:
        raise RuntimeError("fail-1")


def _run(monkeypatch, *, params=None, target_factory=None, text=""):
    if params is None:
        params = {}
    if target_factory is None:
        target_factory = lambda: BadAgent().run(text)

    monkeypatch.setenv("MANAGER_ROUTE_ALLOWLIST", "")
    monkeypatch.setenv("MANAGER_ROUTE_DENYLIST", "")
    monkeypatch.setenv("MANAGER_ENABLE_GOVERNOR_HOOKS", "0")
    monkeypatch.setenv("AGENT_TELEMETRY_PATH", str(Path("logs") / "test-envelope.jsonl"))
    for k, v in params.items():
        monkeypatch.setenv(k, v)
    return _run_with_meta("BadAgent", "test:raw_exception", target_factory)


def test_manager_dispatch_converts_exception_to_envelope(monkeypatch):
    resp = _run(monkeypatch)
    assert isinstance(resp, str)
    parsed = json.loads(resp)
    assert parsed.get("ok") is False
    assert parsed.get("kind") in {"dispatch_error", "execution_error"}


def test_manager_dispatch_never_returns_raw_traceback_substring(monkeypatch):
    resp = _run(monkeypatch)
    assert isinstance(resp, str)
    lower = resp.lower()
    assert "traceback" not in lower


def test_manager_dispatch_preserves_request_id_field(monkeypatch):
    resp = _run(monkeypatch)
    parsed = json.loads(resp)
    assert "request_id" in parsed
    assert parsed["request_id"]


def test_manager_dispatch_timing_is_recorded_on_failure(monkeypatch):
    resp = _run(monkeypatch)
    parsed = json.loads(resp)
    assert "latency_ms" in parsed or "ts" in parsed
