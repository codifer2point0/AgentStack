import agents.manager_agent as manager


def test_route_explicit_ddg_goes_web_agent(monkeypatch):
    class FakeWebAgent:
        def run(self, text: str) -> str:
            return "web-ok"

    import agents.specialty_web_agent as webmod
    monkeypatch.setattr(webmod, "WebAgent", FakeWebAgent)

    out = manager.route_message("/ddg latest ai")
    assert out == "web-ok"


def test_route_tool_call_json_goes_tool_router(monkeypatch):
    class FakeToolRouter:
        def run(self, text: str) -> str:
            return "tool-ok"

    import agents.specialty_tool_agent as tmod
    monkeypatch.setattr(tmod, "ToolRouterAgent", FakeToolRouter)

    out = manager.route_message('{"tool":"calculator","args":{"expression":"1+1"}}')
    assert out == "tool-ok"


def test_route_chat_fallback_handles_timeout_message(monkeypatch):
    class FakeChatAgent:
        def __init__(self, *args, **kwargs):
            pass

        def run(self, text: str) -> str:
            return "OllamaChatAgent timeout: local model did not respond in time."

    import agents.specialty_ollama_chat_agent as cmod
    monkeypatch.setattr(cmod, "OllamaChatAgent", FakeChatAgent)

    out = manager.route_message("hello there")
    assert "timeout" in out.lower()


def test_route_pdf_heuristic_goes_txtbot(monkeypatch):
    class FakeTxtBotAgent:
        def run(self, text: str) -> str:
            return "txtbot-ok"

    # Patch where the symbol is actually used (manager module namespace),
    # because manager imports agent classes inside route_message.
    monkeypatch.setitem(manager.__dict__, "TxtBotAgent", FakeTxtBotAgent)

    # Force heuristic branch directly to avoid external imports/execution paths.
    monkeypatch.setattr(manager, "_looks_like_pdf_task", lambda _t: True)
    monkeypatch.setattr(manager, "_looks_like_web_task", lambda _t: False)
    monkeypatch.setattr(manager, "_looks_like_math_task", lambda _t: False)
    monkeypatch.setattr(manager, "_looks_like_file_task", lambda _t: False)
    monkeypatch.setattr(manager, "_looks_like_weather_task", lambda _t: False)
    monkeypatch.setattr(manager, "_looks_like_wikipedia_task", lambda _t: False)
    monkeypatch.setattr(manager, "_looks_like_code_tools_task", lambda _t: False)
    monkeypatch.setattr(manager, "_looks_like_code_task", lambda _t: False)

    # Also force route to use our fake by patching the module import path object.
    import agents.specialty_txtbot_agent as tmod
    monkeypatch.setattr(tmod, "TxtBotAgent", FakeTxtBotAgent)

    out = manager.route_message("can you answer this pdf question from my document")
    assert out == "txtbot-ok"


def test_route_wikipedia_explicit_goes_wikipedia(monkeypatch):
    class FakeWikipediaAgent:
        def run(self, text: str) -> str:
            return "wiki-ok"

    import agents.specialty_tools_wikipedia_agent as wmod
    monkeypatch.setattr(wmod, "WikipediaAgent", FakeWikipediaAgent)

    out = manager.route_message("/wikipedia Alan Turing")
    assert out == "wiki-ok"


def test_route_code_tools_explicit_goes_code_tools(monkeypatch):
    class FakeCodeToolsAgent:
        def run(self, text: str) -> str:
            return "code-tools-ok"

    import agents.specialty_tools_code_agent as cmod
    monkeypatch.setattr(cmod, "CodeToolsAgent", FakeCodeToolsAgent)

    out = manager.route_message("/code_search function route_message")
    assert out == "code-tools-ok"


def test_route_ambiguous_prefers_explicit_web(monkeypatch):
    class FakeWebAgent:
        def run(self, text: str) -> str:
            return "web-ok"

    import agents.specialty_web_agent as wmod
    monkeypatch.setattr(wmod, "WebAgent", FakeWebAgent)

    out = manager.route_message("/web_search debug traceback fix")
    assert out == "web-ok"


def test_route_build_explicit_goes_build_agent(monkeypatch):
    class FakeBuildAgent:
        def run(self, text: str) -> str:
            return "build-ok"

    import agents.specialty_build_agent as bmod
    monkeypatch.setattr(bmod, "BuildAgent", FakeBuildAgent)

    out = manager.route_message("/build implement auth with tests")
    assert out == "build-ok"


def test_route_jobs_explicit_goes_build_agent(monkeypatch):
    class FakeBuildAgent:
        def run(self, text: str) -> str:
            return "jobs-ok"

    import agents.specialty_build_agent as bmod
    monkeypatch.setattr(bmod, "BuildAgent", FakeBuildAgent)

    out = manager.route_message("/jobs")
    assert out == "jobs-ok"


def test_route_build_watch_explicit_goes_build_agent(monkeypatch):
    class FakeBuildAgent:
        def run(self, text: str) -> str:
            return "watch-ok"

    import agents.specialty_build_agent as bmod
    monkeypatch.setattr(bmod, "BuildAgent", FakeBuildAgent)

    out = manager.route_message("/build_watch latest")
    assert out == "watch-ok"


def test_route_build_agent_returns_envelope_for_missing_goal():
    from agents.specialty_build_agent import BuildAgent

    out = BuildAgent().run("/build")
    assert '"agent": "BuildAgent"' in out
    assert '"ok": false' in out
    assert '"kind": "missing_goal"' in out


def test_route_low_confidence_returns_clarification(monkeypatch):
    monkeypatch.setattr(manager, "_heuristic_candidates", lambda _t: [("CodingAgent", "heuristic:coding", 0.1)])

    class FakeCfg:
        routing_confidence_threshold = 0.55
        telemetry_path = "logs/test.jsonl"
        manager_max_input_chars = 4000
        manager_allowlist = ()
        manager_denylist = ()

    monkeypatch.setattr(manager, "load_runtime_config", lambda: FakeCfg())

    out = manager.route_message("maybe do something idk")
    assert "please clarify your intent" in out.lower()


def test_route_tie_prefers_faster_agent(monkeypatch):
    monkeypatch.setattr(
        manager,
        "_heuristic_candidates",
        lambda _t: [("CodingAgent", "heuristic:coding", 0.75), ("MathAgent", "heuristic:math", 0.75)],
    )

    class FakeCfg:
        routing_confidence_threshold = 0.55
        telemetry_path = "logs/test.jsonl"
        manager_max_input_chars = 4000
        manager_allowlist = ()
        manager_denylist = ()

    monkeypatch.setattr(manager, "load_runtime_config", lambda: FakeCfg())

    class FakeMathAgent:
        def run(self, text: str) -> str:
            return "math-fast"

    import agents.specialty_tools_math_agent as mmod
    monkeypatch.setattr(mmod, "MathAgent", FakeMathAgent)

    out = manager.route_message("2+2 and maybe debug this")
    assert out == "math-fast"
