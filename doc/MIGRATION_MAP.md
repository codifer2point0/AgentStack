# Migration Map (Phase 1 - Compatibility First)

This project now has a canonical package schema under `src/chat2/` while preserving old imports.

## Canonical package layout

- `src/chat2/core/`
- `src/chat2/tools/`
- `src/chat2/agents/`
- `src/chat2/adapters/`
- `src/chat2/cli/`

## Old -> Canonical mapping

- `config.py` -> `src/chat2/core/config.py`
- `tools.py` -> `src/chat2/tools/router.py`
- `agents/manager_agent.py` -> `src/chat2/agents/manager.py`
- `agents/specialty_ollama_chat_agent.py` -> `src/chat2/agents/chat_agent.py`
- `agents/specialty_web_agent.py` -> `src/chat2/agents/web_agent.py`
- `agents/management_adapter.py` -> `src/chat2/adapters/management.py`
- `agents/management_cli.py` -> `src/chat2/cli/management.py`

## Notes

- Phase 1 uses compatibility re-export modules in `src/chat2/*`.
- Existing imports continue to work.
- Phase 2 can migrate imports in code/tests to canonical paths and then deprecate old paths.
