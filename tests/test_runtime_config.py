import os
import pytest

from agents.runtime_config import (
    load_runtime_config,
    _parse_bool_env,
    _parse_csv_env,
    _clamp,
    _clamp_int,
    RuntimeConfig,
)


def _cfg(monkeypatch, **env):
    base = {
        "OLLAMA_URL": "http://localhost:11434",
        "DEFAULT_MODEL": "llama3.2",
        "AGENT_TELEMETRY_PATH": "logs/agent_events.jsonl",
        "ROUTING_CONFIDENCE_THRESHOLD": "0.55",
        "MANAGER_MAX_INPUT_CHARS": "4000",
        "MANAGER_ENABLE_GOVERNOR_HOOKS": "0",
        "MANAGER_DEBUG_SAMPLE_RATE": "0.0",
    }
    base.update(env)
    for k, v in base.items():
        if v is None:
            monkeypatch.delenv(k, raising=False)
        else:
            monkeypatch.setenv(k, v)
    return load_runtime_config()


def test_default_config_loads_without_env(monkeypatch):
    for key in [
        "OLLAMA_URL",
        "DEFAULT_MODEL",
        "AGENT_TELEMETRY_PATH",
        "ROUTING_CONFIDENCE_THRESHOLD",
        "MANAGER_MAX_INPUT_CHARS",
        "MANAGER_ENABLE_GOVERNOR_HOOKS",
        "MANAGER_DEBUG_SAMPLE_RATE",
    ]:
        monkeypatch.delenv(key, raising=False)
    cfg = load_runtime_config()
    assert isinstance(cfg, RuntimeConfig)
    assert cfg.ollama_url == "http://localhost:11434"
    assert cfg.default_model == "llama3.2"
    assert cfg.routing_confidence_threshold == 0.55
    assert cfg.manager_max_input_chars == 4000
    assert cfg.manager_enable_governor_hooks is False
    assert cfg.manager_debug_sample_rate == 0.0


def test_env_overrides_applied(monkeypatch):
    cfg = _cfg(
        monkeypatch,
        OLLAMA_URL="http://ollama:11434",
        DEFAULT_MODEL="llama3",
        MANAGER_MAX_INPUT_CHARS="8000",
        ROUTING_CONFIDENCE_THRESHOLD="0.7",
    )
    assert cfg.ollama_url == "http://ollama:11434"
    assert cfg.default_model == "llama3"
    assert cfg.manager_max_input_chars == 8000
    assert cfg.routing_confidence_threshold == pytest.approx(0.7)


def test_invalid_float_env_clamps_to_fallback(monkeypatch):
    cfg = _cfg(monkeypatch, ROUTING_CONFIDENCE_THRESHOLD="not-a-float")
    assert cfg.routing_confidence_threshold == 0.55

    cfg = _cfg(monkeypatch, ROUTING_CONFIDENCE_THRESHOLD="1.5")
    assert cfg.routing_confidence_threshold == 0.55

    cfg = _cfg(monkeypatch, ROUTING_CONFIDENCE_THRESHOLD="-0.1")
    assert cfg.routing_confidence_threshold == 0.55


def test_invalid_int_env_clamps_to_fallback(monkeypatch):
    cfg = _cfg(monkeypatch, MANAGER_MAX_INPUT_CHARS="abc")
    assert cfg.manager_max_input_chars == 4000

    cfg = _cfg(monkeypatch, MANAGER_MAX_INPUT_CHARS="50")
    assert cfg.manager_max_input_chars == 4000

    cfg = _cfg(monkeypatch, MANAGER_MAX_INPUT_CHARS="999999")
    assert cfg.manager_max_input_chars == 4000


def test_bool_env_parsing(monkeypatch):
    monkeypatch.setenv("BOOL_VAR", "true")
    assert _parse_bool_env("BOOL_VAR", False) is True
    monkeypatch.setenv("BOOL_VAR", "TRUE")
    assert _parse_bool_env("BOOL_VAR", False) is True
    monkeypatch.setenv("BOOL_VAR", "yes")
    assert _parse_bool_env("BOOL_VAR", False) is True
    monkeypatch.setenv("BOOL_VAR", "on")
    assert _parse_bool_env("BOOL_VAR", False) is True
    monkeypatch.setenv("BOOL_VAR", "1")
    assert _parse_bool_env("BOOL_VAR", False) is True
    monkeypatch.setenv("BOOL_VAR", "0")
    assert _parse_bool_env("BOOL_VAR", False) is False
    monkeypatch.setenv("BOOL_VAR", "false")
    assert _parse_bool_env("BOOL_VAR", False) is False
    monkeypatch.setenv("BOOL_VAR", "no")
    assert _parse_bool_env("BOOL_VAR", False) is False


def test_csv_env_parsing_strips_and_dedupes(monkeypatch):
    monkeypatch.setenv("MANAGER_ROUTE_ALLOWLIST", " WebAgent , , MathAgent , math-agent ")
    out = _parse_csv_env("MANAGER_ROUTE_ALLOWLIST")
    assert out == ("WebAgent", "MathAgent", "math-agent")

    monkeypatch.setenv("MANAGER_ROUTE_ALLOWLIST", "   ")
    assert _parse_csv_env("MANAGER_ROUTE_ALLOWLIST") == ()


def test_allowlist_denylist_round_trip(monkeypatch):
    cfg = _cfg(
        monkeypatch,
        MANAGER_ROUTE_ALLOWLIST="WeatherAgent,WikipediaAgent",
        MANAGER_ROUTE_DENYLIST="MathAgent",
    )
    assert cfg.manager_allowlist == ("WeatherAgent", "WikipediaAgent")
    assert cfg.manager_denylist == ("MathAgent",)


def test_debug_sample_rate_clamps(monkeypatch):
    cfg = _cfg(monkeypatch, MANAGER_DEBUG_SAMPLE_RATE="not-a-float")
    assert cfg.manager_debug_sample_rate == 0.0

    cfg = _cfg(monkeypatch, MANAGER_DEBUG_SAMPLE_RATE="1.5")
    assert cfg.manager_debug_sample_rate == 0.0

    cfg = _cfg(monkeypatch, MANAGER_DEBUG_SAMPLE_RATE="-0.2")
    assert cfg.manager_debug_sample_rate == 0.0


def test_clamp_and_clamp_int_helpers():
    assert _clamp("abc", 0.0, 1.0, 0.5) == 0.5
    assert _clamp("2", 0.0, 1.0, 0.5) == 0.5
    assert _clamp("-1", 0.0, 1.0, 0.5) == 0.5
    assert _clamp("0.3", 0.0, 1.0, 0.5) == 0.3

    assert _clamp_int(None, 0, 100, 50) == 50
    assert _clamp_int("abc", 0, 100, 50) == 50
    assert _clamp_int("50", 0, 100, 50) == 50
    assert _clamp_int("200", 0, 100, 50) == 50
    assert _clamp_int("-10", 0, 100, 50) == 50
