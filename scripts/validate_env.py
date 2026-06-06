from __future__ import annotations

import os
import stat
from typing import Any

from agents.runtime_config import load_runtime_config


def validate_env() -> list[dict[str, Any]]:
    cfg = load_runtime_config()
    issues: list[dict[str, Any]] = []

    allow = list(getattr(cfg, "manager_allowlist", ()) or ())
    deny = list(getattr(cfg, "manager_denylist", ()) or ())
    overlap = sorted(set(allow) & set(deny))
    if overlap:
        issues.append(
            {
                "severity": "error",
                "code": "allow_deny_overlap",
                "message": "manager_allowlist and manager_denylist overlap",
                "details": {"overlap": overlap},
            }
        )

    governor = bool(getattr(cfg, "manager_enable_governor_hooks", False))
    debug_rate = float(getattr(cfg, "manager_debug_sample_rate", 0.0) or 0.0)
    if governor and debug_rate > 0:
        issues.append(
            {
                "severity": "warning",
                "code": "governor_with_debug",
                "message": "governor hooks enabled with non-zero debug sample rate; expect extra routing debug output",
                "details": {
                    "governor_enabled": governor,
                    "debug_sample_rate": debug_rate,
                },
            }
        )

    confidence = float(getattr(cfg, "routing_confidence_threshold", 0.55) or 0.55)
    if confidence < 0.2 or confidence > 0.95:
        issues.append(
            {
                "severity": "warning",
                "code": "unusual_routing_confidence",
                "message": "routing confidence threshold is outside the typical useful band",
                "details": {"routing_confidence_threshold": confidence},
            }
        )

    return issues


def _cli(argv: list[str] | None = None) -> int:
    try:
        issues = validate_env()
    except Exception as e:
        print(f"validation_failed: {e}")
        return 2

    if not issues:
        print("ok: no incompatible environment combinations detected")
        return 0

    for item in issues:
        sev = item.get("severity", "info")
        code = item.get("code", "unknown")
        msg = item.get("message", "")
        print(f"{sev}: {code}: {msg}")
        details = item.get("details")
        if details:
            for k, v in details.items():
                print(f"  {k}={v!r}")
    return 1 if any(i.get("severity") == "error" for i in issues) else 0


if __name__ == "__main__":
    raise SystemExit(_cli())
