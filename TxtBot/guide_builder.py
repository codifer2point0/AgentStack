"""Guide builder module for TxtBot.

Generates structured guides and diagrams from ingested document context.
"""
from __future__ import annotations

import os
import sys
import re
import json
from typing import List, Optional

# Ensure repo root on path so we can import rag and TxtBot.config
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from rag import DocumentStore
import TxtBot.config as txtbot_config


class GuideBuilder:
    def __init__(self):
        self.store = DocumentStore(persist_path=txtbot_config.DOCUMENT_STORE_PATH)
        self.ollama_url = txtbot_config.OLLAMA_URL
        self.model = txtbot_config.DEFAULT_MODEL
        self.model_params = txtbot_config.MODEL_OPTIONS.get(
            self.model, {"temperature": 0.2, "top_p": 0.9, "top_k": 40}
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _get_context(self, query: str, top_k: int = 8) -> str:
        chunks = self.store.get_relevant_chunks(query, top_k=top_k)
        return "\n\n".join(c.content for c in chunks)

    def _ollama_generate(self, prompt: str) -> str:
        import requests

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a technical writer for industrial plating guides. "
                    "Use ONLY the provided context. "
                    "Output valid Markdown. "
                    "For Mermaid diagrams, use ```mermaid code blocks. "
                    "Never hallucinate values. If a value is missing, write 'not specified'."
                ),
            },
            {"role": "user", "content": prompt},
        ]
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "num_predict": 1024,
            "options": self.model_params,
        }
        r = requests.post(
            f"{self.ollama_url}/api/chat",
            json=payload,
            timeout=120,
        )
        r.raise_for_status()
        return (r.json().get("message", {}).get("content", "") or "").strip()

    # ------------------------------------------------------------------
    # Public builders
    # ------------------------------------------------------------------
    def build_troubleshooting_guide(self, topic: str = "nickel plating") -> str:
        context = self._get_context(f"troubleshooting {topic} defects causes corrective actions")
        prompt = (
            "Build a troubleshooting guide in Markdown from the context below.\n"
            "For each defect/problem, list:\n"
            "- Causes\n"
            "- Corrective Actions\n"
            "- Exact temperatures, concentrations, pH values when present\n\n"
            "Group related items. Use tables when possible.\n\n"
            f"[CONTEXT]\n{context}\n\n[END CONTEXT]\n\n"
            "Troubleshooting Guide:"
        )
        return self._ollama_generate(prompt)

    def build_chemistry_guide(self, topic: str = "nickel plating") -> str:
        context = self._get_context(f"chemistry {topic} formulation ingredients operating parameters")
        prompt = (
            "Build a chemistry reference guide in Markdown from the context below.\n"
            "Include:\n"
            "- Solution formulations (ingredients + typical values)\n"
            "- Role of each ingredient\n"
            "- Key operating parameters (temperature, pH, current density, etc.)\n"
            "- Any calculations or formulas mentioned\n\n"
            "Use tables for numeric data.\n\n"
            f"[CONTEXT]\n{context}\n\n[END CONTEXT]\n\n"
            "Chemistry Guide:"
        )
        return self._ollama_generate(prompt)

    def build_diagram(self, topic: str, kind: str = "flowchart") -> str:
        context = self._get_context(f"{topic} troubleshooting process chemistry flow")
        kind = (kind or "flowchart").lower()

        if kind == "flowchart":
            instruction = (
                "Create a Mermaid flowchart TD diagram from the context. "
                "Show the process, decision points, or troubleshooting flow. "
                "Keep it concise but logically complete. Output ONLY the mermaid code block."
            )
        elif kind == "mindmap":
            instruction = (
                "Create a Mermaid mindmap diagram from the context. "
                "Center it on the main topic with branches for causes, effects, and corrections. "
                "Output ONLY the mermaid code block."
            )
        else:
            instruction = (
                "Create a Mermaid diagram (flowchart or mindmap) from the context. "
                "Output ONLY the mermaid code block."
            )

        prompt = (
            f"[CONTEXT]\n{context}\n\n[END CONTEXT]\n\n{instruction}\n\nMermaid diagram:"
        )
        return self._ollama_generate(prompt)

    def build_checklist(self, topic: str) -> str:
        context = self._get_context(
            f"{topic} steps procedures tasks employee checklist requirements", top_k=10
        )
        prompt = (
            "Build a step-by-step employee checklist in Markdown from the context below.\n"
            "Rules:\n"
            "- Extract the concrete, sequential tasks an employee must perform for: "
            f"'{topic}'.\n"
            "- Use a numbered list (1. 2. 3. ...). Each item is a single clear action.\n"
            "- Group items under short section headings (e.g. 'Before you start', "
            "'Step-by-step', 'Verification', 'Sign-off') when the context supports it.\n"
            "- Include any verification/acceptance criteria or sign-off requirements "
            "exactly as stated in the context.\n"
            "- Never invent steps. If the context lacks a detail, write 'not specified'.\n"
            "- Be concise and grounded on the provided context only.\n\n"
            f"[CONTEXT]\n{context}\n\n[END CONTEXT]\n\n"
            "Employee Checklist:"
        )
        return self._ollama_generate(prompt)

    def build_full_guide(self, topic: str = "nickel plating") -> str:
        chem = self.build_chemistry_guide(topic)
        ts = self.build_troubleshooting_guide(topic)
        dia = self.build_diagram(topic, kind="flowchart")

        guide = f"# {topic.title()} Guide\n\n"
        guide += "## Chemistry Reference\n\n" + chem + "\n\n"
        guide += "## Troubleshooting Procedures\n\n" + ts + "\n\n"
        guide += "## Process Flow Diagram\n\n" + dia + "\n"
        return guide
