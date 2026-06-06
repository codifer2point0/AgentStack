from __future__ import annotations

"""Weather abilities specialty agent.

Strict prompt behavior:
- Only supports the repo tool `weather`.
- Never invent tool arguments.
- Only returns tool results.

Accepted formats:
- `/weather <location>`
- JSON tool call: {"tool":"weather","args":{"location":"..."}}
"""

import json
import os
import sys
from typing import Any, Dict

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from tools import execute_tool


class WeatherAgent:
    def run(self, text: str) -> str:
        t = text.strip()

        if t.startswith("/weather"):
            loc = t.split(" ", 1)[1].strip() if " " in t else ""
            if not loc:
                return "WeatherAgent: missing location. Usage: /weather <location>"
            try:
                return execute_tool("weather", {"location": loc})
            except json.JSONDecodeError:
                return "WeatherAgent: invalid tool response."
            except Exception as e:
                return f"WeatherAgent: query failed ({e})"

        if t.startswith("{") and t.endswith("}"):
            try:
                data: Dict[str, Any] = json.loads(t)
                if isinstance(data, dict) and data.get("tool") == "weather":
                    args = data.get("args", {})
                    loc = str(args.get("location", "")).strip()
                    if not loc:
                        return "WeatherAgent: missing 'location' in JSON tool call."
                    return execute_tool("weather", {"location": loc})
            except json.JSONDecodeError:
                return "WeatherAgent: invalid JSON payload."
            except Exception as e:
                return f"WeatherAgent: tool execution failed ({e})"

        return "WeatherAgent: unsupported request. Use /weather <location>."

