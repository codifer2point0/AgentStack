# TODO - Phase 2 Refactor & Normalization

- [x] Create shared response utility module
  - [x] `agents/response_utils.py`
- [ ] Normalize BuildAgent response contract using shared envelope
  - [ ] `agents/specialty_build_agent.py`
- [ ] Normalize orchestrator output contract where safe
  - [ ] `agents/build_orchestrator.py`
- [ ] Normalize manager/CLI formatting glue (non-breaking)
  - [ ] `agents/management_cli.py`
- [ ] Add/adjust tests for `/build` response contract and routing
  - [ ] `tests/test_manager_routing.py`
  - [ ] `tests/test_management_cli.py`
- [ ] Regression test run
  - [ ] `python -m pytest -q tests/test_manager_routing.py tests/test_management_cli.py tests/test_web_agent.py`
- [ ] Summarize Phase 2 changes and remaining risks
