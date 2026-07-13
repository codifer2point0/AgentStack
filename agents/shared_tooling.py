from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional, Tuple


REQUIRED_TOOL_KEYS = ("tool",)


def validate_tool_payload(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("tool_payload_must_be_object")
    missing = [key for key in REQUIRED_TOOL_KEYS if key not in raw]
    if missing:
        raise ValueError(f"tool_payload_missing_keys:{missing}")
    tool_value = raw.get("tool")
    if not isinstance(tool_value, str) or not str(tool_value or "").strip():
        raise ValueError("tool_name_must_be_nonempty_string")
    args = raw.get("args", {}) or {}
    if not isinstance(args, dict):
        raise ValueError("tool_args_must_be_object")
    return {"tool": str(tool_value).strip(), "args": args}


def safe_command(text: str, blocked_prefixes: Tuple[str, ...]) -> Optional[str]:
    lowered = (text or "").strip().lower()
    for prefix in blocked_prefixes:
        if lowered.startswith(prefix):
            return prefix
    return None


def write_text(path: str, content: str) -> Dict[str, Any]:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(content)
    return {"path": path, "bytes": len(content.encode("utf-8"))}


def with_fallback(
    fn,
    fallback,
    *,
    retries: int = 0,
    label: str = "unnamed",
) -> Tuple[Any, bool, str]:
    output = None
    last_error = ""
    success = False
    for _ in range(max(0, int(retries)) + 1):
        try:
            output = fn()
            success = True
            return success, output, ""
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}:{exc}"
    if not success:
        try:
            output = fallback()
            success = True
            last_error = ""
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}:{exc}"
    return success, output, last_error
