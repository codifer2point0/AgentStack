# TODO - Ollama Management Agent Strengthening

- [x] Refactor `agents/manager_agent.py` routing priority:
  - [x] Explicit command/tool routes first (`/tools`, JSON tool call, `/web_search`, `/url_scrape`, `/calculator`, `/file_*`, `/weather`, `/wikipedia`, `/code_*`, `/ingest`, `/ask` pdf/doc)
  - [x] Intent heuristics second (code/web/math/file/weather/wiki/pdf)
  - [x] General chat fallback last
  - [x] Add safer JSON tool-call detection
- [x] Improve `agents/specialty_ollama_chat_agent.py` for stronger chat + lower latency:
  - [x] Add concise management-chat system prompt shaping
  - [x] Add env-configurable low-latency profile (`num_predict`, timeout)
  - [x] Use connect/read timeout tuple for responsiveness
- [x] Sanity-check routing behavior with representative prompts
- [ ] Strengthen existing WebAgent for DuckDuckGo command aliases and robust input handling
  - [ ] Add `/ddg` and `/duckduckgo` alias handling in `agents/specialty_web_agent.py`
  - [ ] Add validation for empty search query and empty scrape URL
  - [ ] Add safe JSON parse handling and deterministic JSON error messages
  - [ ] Add manager explicit routing for `/ddg` and `/duckduckgo`
  - [ ] Test `/ddg` and `/duckduckgo` flows through manager routing
- [ ] Phase 1 improvements
  - [ ] Add routing observability in `agents/manager_agent.py` (env-gated debug metadata)
  - [ ] Add timeout-safe fallback in `agents/specialty_ollama_chat_agent.py`
  - [ ] Add shared non-breaking response helper module
  - [ ] Add initial automated tests for manager routing and web agent
  - [ ] Run tests and fix regressions
- [ ] Phase 2 improvements
  - [ ] Expand manager routing heuristic disambiguation (wikipedia/code-tools/pdf/ambiguous prompts)
  - [ ] Improve WebAgent JSON unsupported-tool handling and stricter NL query cleaning
  - [ ] Add tests for uncovered manager/web branches
  - [ ] Add lightweight benchmark/smoke script for routing latency visibility
  - [ ] Run full updated test suite and fix regressions
- [ ] Mark completed tasks and summarize outcomes

## CLI Improvement Plan

- [x] Upgrade `agents/management_cli.py` to argparse CLI:
  - [x] Add `--once`
  - [x] Add `--debug-routing`
  - [x] Add `--show-latency`
  - [x] Add `--plain`
- [x] Preserve compatibility for:
  - [x] `management_cli.py`
  - [x] `src/chat2/cli/management.py`
- [x] Improve interactive UX (`/help`, clean output/errors)
- [x] Add CLI tests
- [x] Run full tests and CLI smoke checks
