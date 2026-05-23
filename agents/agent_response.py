from __future__ import annotations

"""Shared non-breaking response helpers for specialty/manager agents.

This module is optional and additive:
- Existing agents can keep returning plain strings.
- Newer flows can use this helper to produce structured metadata internally.
"""

from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional


@dataclass
class AgentResponse:
    status: str
    agent: str
    content: str
    error: Optional[str] = None
    latency_ms: Optional[float] = None
    route_rule: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def ok(agent: str, content: str, latency_ms: Optional[float] = None, route_rule: Optional[str] = None) -> AgentResponse:
    return AgentResponse(
        status="ok",
        agent=agent,
        content=content,
        error=None,
        latency_ms=latency_ms,
        route_rule=route_rule,
    )


def fail(agent: str, error: str, content: str = "", latency_ms: Optional[float] = None, route_rule: Optional[str] = None) -> AgentResponse:
    return AgentResponse(
        status="error",
        agent=agent,
        content=content,
        error=error,
        latency_ms=latency_ms,
        route_rule=route_rule,
    )
