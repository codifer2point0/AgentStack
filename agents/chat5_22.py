from __future__ import annotations

"""Adapter around chat5.22.py.

This exists because chat5.22.py filename is not a valid Python module name.
We implement a minimal wrapper by duplicating the relevant parts:
- Ollama chat call
- tool loop

Strict tools prompt is not fully enforced here; higher-level manager decides routing.
"""

import json
import os
import sys
import uuid
from typing import Dict, Any, Optional

import requests

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from config import OLLAMA_URL, DEFAULT_MODEL, MODEL_OPTIONS, SYSTEM_PROMPT
from tools import execute_tool
from rag import get_rag_engine


class ChatAgentProgram:
    def __init__(self, model: Optional[str] = None, ollama_url: Optional[str] = None, enable_memory: bool = False, enable_rag: bool = False, enable_tools: bool = True):
        self.session_id = str(uuid.uuid4())
        self.ollama_url = ollama_url or OLLAMA_URL
        self.model = model or DEFAULT_MODEL
        self.enable_rag = enable_rag
        self.enable_tools = enable_tools

        self.model_params = MODEL_OPTIONS.get(self.model, {"temperature": 0.7, "top_p": 0.9, "top_k": 40})
        self.rag = get_rag_engine() if enable_rag else None

        self._check_connection()

        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    def _check_connection(self):
        r = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
        r.raise_for_status()

    def _build_messages(self, user_input: str):
        msgs = [self.messages[0]]
        if self.rag and self.enable_rag:
            ctx = self.rag.get_context_for_query(user_input)
            if ctx.strip():
                msgs.append({"role": "system", "content": f"RAG:\n{ctx}"})
        msgs.append({"role": "user", "content": user_input})
        return msgs

    def _call_ollama(self, messages):
        prompt = "\n".join(f"{m['role']}: {m['content']}" for m in messages) + "\nassistant:"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "num_predict": 256,
            **self.model_params,
        }
        r = requests.post(f"{self.ollama_url}/api/generate", json=payload, timeout=120)
        r.raise_for_status()
        return r.json().get("response", "").strip()

    def _parse_tool_call(self, text: str) -> Optional[Dict[str, Any]]:
        t = text.strip()
        if not (t.startswith("{") and t.endswith("}")):
            return None
        try:
            data = json.loads(t)
            if isinstance(data, dict) and "tool" in data:
                return data
        except Exception:
            return None
        return None

    def chat(self, user_input: str) -> str:
        messages = self._build_messages(user_input)
        for _ in range(5):
            resp = self._call_ollama(messages)
            call = self._parse_tool_call(resp) if self.enable_tools else None
            if not call:
                return resp
            tool, args = call["tool"], call.get("args", {})
            result = execute_tool(tool, args)
            messages.append({"role": "assistant", "content": json.dumps(call)})
            messages.append({"role": "system", "content": f"Tool result:\n{result}"})
        return "Tool loop limit reached."

