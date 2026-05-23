from __future__ import annotations

import agents.management_cli as cli


def test_once_mode_success(monkeypatch, capsys):
    monkeypatch.setattr(cli, "route_message", lambda text: f"ok:{text}")
    rc = cli.run_cli(["--once", "hello", "--show-latency", "--plain"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "ok:hello" in out
    assert "[latency_ms]" in out


def test_once_mode_error(monkeypatch, capsys):
    def boom(_):
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "route_message", boom)
    rc = cli.run_cli(["--once", "hello"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "Error: boom" in out


def test_debug_routing_flag_sets_env(monkeypatch):
    monkeypatch.setenv("MANAGER_DEBUG_ROUTING", "0")
    monkeypatch.setattr(cli, "route_message", lambda text: "ok")
    rc = cli.run_cli(["--debug-routing", "--once", "ping"])
    assert rc == 0
    assert cli.os.environ.get("MANAGER_DEBUG_ROUTING") == "1"


def test_once_mode_rejects_empty_message(capsys):
    rc = cli.run_cli(["--once", " "])
    out = capsys.readouterr().out
    assert rc == 2
    assert "cannot be empty" in out


def test_once_mode_coach_hint_on_pdf_like_prompt(monkeypatch, capsys):
    monkeypatch.setattr(cli, "route_message", lambda text: "")
    rc = cli.run_cli(["--once", "what oil does the john deere 210 take?", "--plain"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Hint: for grounded PDF answers" in out
    assert "/ingest <pdf-or-folder-path>" in out
    assert "/ask <your question>" in out


def test_once_mode_no_coach_hint_for_explicit_commands(monkeypatch, capsys):
    monkeypatch.setattr(cli, "route_message", lambda text: "ok")
    rc = cli.run_cli(["--once", "/ask what oil does the john deere 210 take?", "--plain"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Hint: for grounded PDF answers" not in out
