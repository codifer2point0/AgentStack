import os
import tempfile
import types

import requests

import tools
from agents.specialty_ollama_chat_agent import OllamaChatAgent


def test_workspace_boundary_blocks_escape():
    out = tools.file_read("../outside.txt")
    assert "Error reading file" in out


def test_workspace_boundary_allows_local_temp(monkeypatch):
    with tempfile.TemporaryDirectory() as d:
        monkeypatch.setenv("TOOL_WORKSPACE_ROOT", d)
        # re-import behavior in-module uses constant; set directly for deterministic test
        tools._WORKSPACE_ROOT = os.path.abspath(d)
        p = os.path.join(d, "a.txt")
        w = tools.file_write(p, "hello")
        assert "Successfully wrote" in w
        r = tools.file_read(p)
        assert r == "hello"


def test_web_search_partial_fallback(monkeypatch):
    calls = {"n": 0}

    class Resp:
        text = "<html><a class='result__a'>R1</a></html>"

    def fake_get(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            return Resp()
        raise requests.exceptions.Timeout("t")

    monkeypatch.setattr(tools.requests, "get", fake_get)
    out = tools.web_search("x")
    assert "R1" in out or "Partial results" in out


def test_ollama_retries_on_timeout(monkeypatch):
    agent = OllamaChatAgent()
    agent.max_retries = 2
    attempts = {"n": 0}

    def fake_post(*args, **kwargs):
        attempts["n"] += 1
        raise requests.exceptions.Timeout("timeout")

    monkeypatch.setattr(requests, "post", fake_post)
    out = agent.run("hello")
    assert "timeout" in out.lower()
    assert attempts["n"] == 3


def test_ollama_retries_on_connection(monkeypatch):
    agent = OllamaChatAgent()
    agent.max_retries = 2
    attempts = {"n": 0}

    def fake_post(*args, **kwargs):
        attempts["n"] += 1
        raise requests.exceptions.ConnectionError("conn")

    monkeypatch.setattr(requests, "post", fake_post)
    out = agent.run("hello")
    assert "connection error" in out.lower()
    assert attempts["n"] == 3


def test_ollama_retries_on_500_then_recovery(monkeypatch):
    agent = OllamaChatAgent()
    agent.max_retries = 2
    attempts = {"n": 0}

    class FakeResponse:
        status_code = 502
        headers = {}

        def raise_for_status(self):
            raise requests.exceptions.HTTPError("502", response=self)

    def flaky_post(*args, **kwargs):
        attempts["n"] += 1
        if attempts["n"] < 2:
            return FakeResponse()
        resp = types.SimpleNamespace(
            raise_for_status=lambda self=None: None,
            json=lambda self=None: {"message": {"content": "ok"}},
            headers={},
            status_code=200,
        )
        return resp

    monkeypatch.setattr(requests, "post", flaky_post)
    out = agent.run("hello")
    assert out == "ok"
    assert attempts["n"] == 2


def test_ollama_fails_after_exhausted_retries(monkeypatch):
    agent = OllamaChatAgent()
    agent.max_retries = 1
    attempts = {"n": 0}

    def fake_post(*args, **kwargs):
        attempts["n"] += 1
        raise requests.exceptions.Timeout("timeout")

    monkeypatch.setattr(requests, "post", fake_post)
    out = agent.run("hello")
    assert "timeout" in out.lower()
    assert attempts["n"] == 2


def test_web_search_retry_after_transport_error(monkeypatch):
    import agents.specialty_web_agent as webmod
    import tools as repo_tools

    calls = {"n": 0}

    class FakeResp:
        text = "<html><a class='result__a'>ok</a></html>"

    def fake_get(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] < 2:
            raise requests.exceptions.ConnectionError("conn")
        return FakeResp()

    monkeypatch.setattr(repo_tools.requests, "get", fake_get)
    repo_tools._tool_cache.clear()
    out = webmod.WebAgent().run("/web_search hello")
    assert "ok" in out
    assert calls["n"] == 2


def test_web_search_returns_error_after_exhaust(monkeypatch):
    import agents.specialty_web_agent as webmod
    import tools as repo_tools

    def fake_get(*args, **kwargs):
        raise requests.exceptions.Timeout("timeout")

    monkeypatch.setattr(repo_tools.requests, "get", fake_get)
    repo_tools._tool_cache.clear()
    out = webmod.WebAgent().run("/web_search hello")
    assert "Search error" in out


def test_url_scrape_returns_error_on_bad_input(monkeypatch):
    import agents.specialty_web_agent as webmod
    import tools as repo_tools

    def fake_get(*args, **kwargs):
        raise ValueError("bad url")

    monkeypatch.setattr(repo_tools.requests, "get", fake_get)
    out = webmod.WebAgent().run("/url_scrape not-a-url")
    assert "Error scraping URL" in out


def test_weather_agent_missing_location(monkeypatch):
    import agents.specialty_tools_weather_agent as wmod
    out = wmod.WeatherAgent().run("/weather")
    assert "missing location" in out.lower()


def test_weather_agent_invalid_json(monkeypatch):
    import agents.specialty_tools_weather_agent as wmod
    out = wmod.WeatherAgent().run("{bad json}")
    assert "invalid" in out.lower() and "json" in out.lower()


def test_wikipedia_agent_missing_query(monkeypatch):
    import agents.specialty_tools_wikipedia_agent as wmod
    out = wmod.WikipediaAgent().run("/wikipedia")
    assert "missing query" in out.lower()


def test_code_tools_agent_malformed_json(monkeypatch):
    import agents.specialty_tools_code_agent as cmod
    out = cmod.CodeToolsAgent().run("{bad-json}")
    assert "invalid" in out.lower() and "json" in out.lower()


def test_txtbot_agent_unavailable_backend(monkeypatch):
    import agents.specialty_txtbot_agent as tmod

    monkeypatch.setattr(tmod, "TxtBot", None)
    out = tmod.TxtBotAgent().run("/ask something?")
    assert "TxtBot backend is not installed" in out


def test_file_agent_idempotent_json_passthrough(monkeypatch):
    import agents.specialty_tools_file_agent as fmod

    def fake_execute_tool(name, args):
        assert isinstance(args, dict), "args should remain dict when passthrough succeeds"
        return f"exec:{name}"

    monkeypatch.setattr(fmod, "execute_tool", fake_execute_tool)
    out = fmod.FileAgent().run('{"tool": "file_list", "args": {"directory": "."}}')
    assert out.startswith("exec:")

