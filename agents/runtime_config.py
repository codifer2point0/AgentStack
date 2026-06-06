from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class RuntimeConfig:
    ollama_url: str
    default_model: str
    routing_confidence_threshold: float
    telemetry_path: str
    manager_max_input_chars: int
    manager_allowlist: tuple[str, ...]
    manager_denylist: tuple[str, ...]
    manager_enable_governor_hooks: bool
    manager_debug_sample_rate: float


def _require_env_or_default(name: str, default: str) -> str:
    v = os.getenv(name, default).strip()
    if not v:
        raise ValueError(f"Invalid empty environment variable: {name}")
    return v


def _parse_csv_env(name: str) -> tuple[str, ...]:
    raw = os.getenv(name, "").strip()
    if not raw:
        return ()
    return tuple(x.strip() for x in raw.split(",") if x.strip())


def _parse_bool_env(name: str, default: bool = False) -> bool:
    raw = os.getenv(name, "1" if default else "0").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def _clamp(v: float, lo: float, hi: float, fallback: float) -> float:
    try:
        f = float(v)
    except Exception:
        return fallback
    if f < lo or f > hi:
        return fallback
    return f


def _clamp_int(v: Optional[str], lo: int, hi: int, fallback: int) -> int:
    try:
        i = int(v)
    except Exception:
        return fallback
    if i < lo or i > hi:
        return fallback
    return i


def load_runtime_config() -> RuntimeConfig:
    ollama_url = _require_env_or_default("OLLAMA_URL", "http://localhost:11434")
    default_model = _require_env_or_default("DEFAULT_MODEL", "llama3.2")
    telemetry_path = _require_env_or_default("AGENT_TELEMETRY_PATH", "logs/agent_events.jsonl")

    threshold = _clamp(
        os.getenv("ROUTING_CONFIDENCE_THRESHOLD"),
        lo=0.0,
        hi=1.0,
        fallback=0.55,
    )
    max_input_chars = _clamp_int(
        os.getenv("MANAGER_MAX_INPUT_CHARS"),
        lo=256,
        hi=200_000,
        fallback=4_000,
    )
    allowlist = _parse_csv_env("MANAGER_ROUTE_ALLOWLIST")
    denylist = _parse_csv_env("MANAGER_ROUTE_DENYLIST")
    enable_governor_hooks = _parse_bool_env("MANAGER_ENABLE_GOVERNOR_HOOKS", False)
    debug_sample_rate = _clamp(
        os.getenv("MANAGER_DEBUG_SAMPLE_RATE"),
        lo=0.0,
        hi=1.0,
        fallback=0.0,
    )

    return RuntimeConfig(
        ollama_url=ollama_url,
        default_model=default_model,
        routing_confidence_threshold=threshold,
        telemetry_path=telemetry_path,
        manager_max_input_chars=max_input_chars,
        manager_allowlist=allowlist,
        manager_denylist=denylist,
        manager_enable_governor_hooks=enable_governor_hooks,
        manager_debug_sample_rate=debug_sample_rate,
    )
