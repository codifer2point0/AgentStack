from agents.specialty_web_agent import WebAgent


def test_web_agent_missing_query():
    agent = WebAgent()
    out = agent.run("/web_search")
    assert "missing search query" in out.lower()


def test_web_agent_missing_url():
    agent = WebAgent()
    out = agent.run("/url_scrape")
    assert "missing url" in out.lower()


def test_web_agent_invalid_json():
    agent = WebAgent()
    out = agent.run("{bad json}")
    assert "invalid json" in out.lower()


def test_web_agent_duckduckgo_phrase_routes_search(monkeypatch):
    agent = WebAgent()

    def fake_execute_tool(name, args):
        assert name == "web_search"
        assert "query" in args and args["query"]
        return "ok-search"

    import agents.specialty_web_agent as mod
    monkeypatch.setattr(mod, "execute_tool", fake_execute_tool)

    out = agent.run("please use duckduckgo to find python requests timeout docs")
    assert out == "ok-search"


def test_web_agent_duckduckgo_phrase_too_short():
    agent = WebAgent()
    out = agent.run("duckduckgo to")
    assert "missing search query" in out.lower()


def test_web_agent_json_unsupported_tool():
    agent = WebAgent()
    out = agent.run('{"tool":"unknown_tool","args":{"x":1}}')
    assert "unsupported json tool" in out.lower()


def test_web_agent_json_url_scrape_happy_path(monkeypatch):
    agent = WebAgent()

    def fake_execute_tool(name, args):
        assert name == "url_scrape"
        assert args["url"] == "https://example.com"
        return "ok-scrape"

    import agents.specialty_web_agent as mod
    monkeypatch.setattr(mod, "execute_tool", fake_execute_tool)

    out = agent.run('{"tool":"url_scrape","args":{"url":"https://example.com"}}')
    assert out == "ok-scrape"
