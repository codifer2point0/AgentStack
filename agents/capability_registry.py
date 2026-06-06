from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class AgentCapability:
    agent_name: str
    commands: List[str]
    intents: List[str]
    latency_class: str  # fast|medium|slow
    side_effect: str  # none|read|write|exec


CAPABILITIES: Dict[str, AgentCapability] = {
    "ToolRouterAgent": AgentCapability(
        agent_name="ToolRouterAgent",
        commands=["/tools", "tool:", "{json_tool_call}"],
        intents=["tool_call", "tool_listing"],
        latency_class="fast",
        side_effect="read",
    ),
    "TxtBotAgent": AgentCapability(
        agent_name="TxtBotAgent",
        commands=["/ingest", "/ask"],
        intents=["pdf_ingest", "pdf_qa", "document_summary"],
        latency_class="medium",
        side_effect="read",
    ),
    "WebAgent": AgentCapability(
        agent_name="WebAgent",
        commands=["/web_search", "/url_scrape", "/ddg", "/duckduckgo"],
        intents=["web_search", "web_scrape"],
        latency_class="medium",
        side_effect="read",
    ),
    "MathAgent": AgentCapability(
        agent_name="MathAgent",
        commands=["/calculator"],
        intents=["math"],
        latency_class="fast",
        side_effect="none",
    ),
    "FileAgent": AgentCapability(
        agent_name="FileAgent",
        commands=["/file_read", "/file_list"],
        intents=["file_ops"],
        latency_class="fast",
        side_effect="read",
    ),
    "WeatherAgent": AgentCapability(
        agent_name="WeatherAgent",
        commands=["/weather"],
        intents=["weather"],
        latency_class="fast",
        side_effect="read",
    ),
    "WikipediaAgent": AgentCapability(
        agent_name="WikipediaAgent",
        commands=["/wikipedia"],
        intents=["wikipedia"],
        latency_class="medium",
        side_effect="read",
    ),
    "CodeToolsAgent": AgentCapability(
        agent_name="CodeToolsAgent",
        commands=["/code_read", "/code_write", "/code_search", "/code_explain", "/code_run"],
        intents=["code_tools"],
        latency_class="medium",
        side_effect="write",
    ),
    "CodingAgent": AgentCapability(
        agent_name="CodingAgent",
        commands=[],
        intents=["coding", "debug", "refactor", "test_fix"],
        latency_class="slow",
        side_effect="write",
    ),
    "BuildAgent": AgentCapability(
        agent_name="BuildAgent",
        commands=["/build", "/build_status", "/build_logs", "/build_stop", "/kill", "/jobs", "/build_watch"],
        intents=["build", "orchestration"],
        latency_class="slow",
        side_effect="exec",
    ),
    "OllamaChatAgent": AgentCapability(
        agent_name="OllamaChatAgent",
        commands=[],
        intents=["general_chat"],
        latency_class="medium",
        side_effect="none",
    ),
}
