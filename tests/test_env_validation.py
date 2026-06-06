from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


ROOT = Path("C:/Users/codys/projects/OllamaFleet")
spec = importlib.util.spec_from_file_location("validate_env", ROOT / "scripts/validate_env.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def _clean_env(monkeypatch):
    for key in [
        "OLLAMA_URL",
        "DEFAULT_MODEL",
        "AGENT_TELEMETRY_PATH",
        "MANAGER_ROUTE_ALLOWLIST",
        "MANAGER_ROUTE_DENYLIST",
        "MANAGER_ENABLE_GOVERNOR_HOOKS",
        "MANAGER_DEBUG_SAMPLE_RATE",
        "ROUTING_CONFIDENCE_THRESHOLD",
        "MANAGER_MAX_INPUT_CHARS",
    ]:
        monkeypatch.delenv(key, raising=False)


def test_clean_env_is_ok(monkeypatch):
    _clean_env(monkeypatch)
    issues = mod.validate_env()
    assert not [i for i in issues if i.get("severity") == "error"]


def test_allow_deny_overlap_is_error(monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.setenv("MANAGER_ROUTE_ALLOWLIST", "TxtBotAgent,WebAgent")
    monkeypatch.setenv("MANAGER_ROUTE_DENYLIST", "WebAgent,MathAgent")
    issues = mod.validate_env()
    errors = [i for i in issues if i.get("severity") == "error"]
    assert errors
    assert errors[0]["code"] == "allow_deny_overlap"
    assert "WebAgent" in errors[0]["details"]["overlap"]


def test_governor_with_debug_is_warning(monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.setenv("MANAGER_ENABLE_GOVERNOR_HOOKS", "1")
    monkeypatch.setenv("MANAGER_DEBUG_SAMPLE_RATE", "0.5")
    issues = mod.validate_env()
    warns = [i for i in issues if i.get("severity") == "warning"]
    assert any(i["code"] == "governor_with_debug" for i in warns)


def test_unusual_confidence_is_warning(monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.setenv("ROUTING_CONFIDENCE_THRESHOLD", "0.99")
    issues = mod.validate_env()
    asserts = [i for i in issues if i.get("severity") == "warning"]
    assert any(i["code"] == "unusual_routing_confidence" for i in asserts)


def test_cli_exit_zero_when_clean(monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    assert mod._cli([]) == 0


def test_cli_exit_one_on_error(monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.setenv("MANAGER_ROUTE_ALLOWLIST", "TxtBotAgent")
    monkeypatch.setenv("MANAGER_ROUTE_DENYLIST", "TxtBotAgent")
    assert mod._cli([]) == 1
