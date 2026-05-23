from __future__ import annotations

"""General-purpose Ollama chat agent (no strict tool enforcement)."""

import os
import sys

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import requests

from config import OLLAMA_URL, DEFAULT_MODEL, MODEL_OPTIONS, SYSTEM_PROMPT


class OllamaChatAgent:
    def __init__(self, model: str | None = None, ollama_url: str | None = None):
        self.ollama_url = ollama_url or OLLAMA_URL
        self.model = model or DEFAULT_MODEL
        self.model_params = MODEL_OPTIONS.get(self.model, {"temperature": 0.7, "top_p": 0.9, "top_k": 40})

        # Latency profile (env-tunable): prefer fast, concise answers in manager fallback chat.
        # OLLAMA_CHAT_NUM_PREDICT defaults lower than before to reduce response latency.
        self.num_predict = int(os.getenv("OLLAMA_CHAT_NUM_PREDICT", "160"))
        # requests timeout tuple = (connect timeout, read timeout)
        self.connect_timeout = float(os.getenv("OLLAMA_CONNECT_TIMEOUT_SEC", "3.0"))
        self.read_timeout = float(os.getenv("OLLAMA_READ_TIMEOUT_SEC", "45.0"))

    def _build_prompt(self, text: str) -> str:
        manager_chat_prompt = (
            f"{SYSTEM_PROMPT}\n"
            "You are the management agent's default chat specialist.\n"
            "Behavior rules:\n"
            "- Be direct, accurate, and concise.\n"
            "- If user asks for tool-style commands, mention exact command forms briefly.\n"
            "- Prefer short actionable responses unless user asks for detail.\n"
        )
        return f"system: {manager_chat_prompt}\nuser: {text}\nassistant:"

    def run(self, text: str) -> str:
        prompt = self._build_prompt(text)
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "num_predict": self.num_predict,
            **self.model_params,
        }
        try:
            r = requests.post(
                f"{self.ollama_url}/api/generate",
                json=payload,
                timeout=(self.connect_timeout, self.read_timeout),
            )
            r.raise_for_status()
            return (r.json().get("response", "") or "").strip()
        except requests.exceptions.Timeout:
            return "OllamaChatAgent timeout: local model did not respond in time. Please retry or reduce prompt size."
        except requests.exceptions.ConnectionError:
            return "OllamaChatAgent connection error: unable to reach Ollama server."
        except Exception as e:
            return f"OllamaChatAgent error: {str(e)}"

