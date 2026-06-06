from __future__ import annotations

import json
import os
import threading
import time
import uuid
from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional


_TELEMETRY_LOCK = threading.RLock()


def _now_ts() -> float:
    return time.time()


def make_request_id() -> str:
    return f"req-{uuid.uuid4().hex[:12]}"


@dataclass
class TelemetryEvent:
    ts: float
    request_id: str
    session_id: Optional[str]
    agent: str
    route_rule: str
    latency_ms: float
    ok: bool
    error_kind: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None


class TelemetryLogger:
    def __init__(self, path: Optional[str] = None) -> None:
        self.path = path or os.getenv("AGENT_TELEMETRY_PATH", "logs/agent_events.jsonl")
        os.makedirs(os.path.dirname(self.path), exist_ok=True)

    def emit(self, event: TelemetryEvent) -> None:
        line = json.dumps(asdict(event), ensure_ascii=False)
        with _TELEMETRY_LOCK:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line + "\n")


LOGGER = TelemetryLogger()


def emit_event(
    *,
    request_id: str,
    session_id: Optional[str],
    agent: str,
    route_rule: str,
    latency_ms: float,
    ok: bool,
    error_kind: Optional[str] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> None:
    LOGGER.emit(
        TelemetryEvent(
            ts=_now_ts(),
            request_id=request_id,
            session_id=session_id,
            agent=agent,
            route_rule=route_rule,
            latency_ms=latency_ms,
            ok=ok,
            error_kind=error_kind,
            meta=meta or {},
        )
    )
