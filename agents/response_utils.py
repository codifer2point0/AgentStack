from __future__ import annotations

import json
from typing import Any


def envelope(
    *,
    agent: str,
    ok: bool,
    kind: str,
    message: str = "",
    data: dict[str, Any] | None = None,
) -> str:
    payload = {
        "agent": agent,
        "ok": ok,
        "kind": kind,
        "message": message,
        "data": data or {},
    }
    return json.dumps(payload, ensure_ascii=False)


def normalize_text_response(resp: Any) -> str:
    if isinstance(resp, str):
        return resp
    try:
        return json.dumps(resp, ensure_ascii=False)
    except Exception:
        return str(resp)
