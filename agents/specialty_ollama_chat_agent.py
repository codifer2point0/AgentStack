from __future__ import annotations

"""General-purpose Ollama chat agent (no strict tool enforcement)."""

import os
import sys

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import requests
import uuid

from config import OLLAMA_URL, DEFAULT_MODEL, MODEL_OPTIONS, SYSTEM_PROMPT


class OllamaChatAgent:
    def __init__(self, model: str | None = None, ollama_url: str | None = None):
        self.ollama_url = ollama_url or OLLAMA_URL
        self.model = model or DEFAULT_MODEL
        self.model_params = MODEL_OPTIONS.get(self.model, {"temperature": 0.7, "top_p": 0.9, "top_k": 40})

    def run(self, text: str) -> str:
        prompt = f"system: {SYSTEM_PROMPT}\nuser: {text}\nassistant:"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "num_predict": 256,
            **self.model_params,
        }
        r = requests.post(f"{self.ollama_url}/api/generate", json=payload, timeout=120)
        r.raise_for_status()
        return (r.json().get("response", "") or "").strip()

