# OllamaFleet TODO

## Phase: hardening + efficiency (complete)
- [x] Agent dispatch boundaries (fail-closed / fail-open)
- [x] Tool execution error handling for specialty agents
- [x] Runtime config validation with env clamping
- [x] Separate runtime-config CLI path + help formatting
- [x] Web search retry + partial results fallback
- [x] Cache seam awareness: tool tests must clear `tools._tool_cache`
- [x] Runtime config env validation + `scripts/validate_env.py`
- [x] Manifest/provider metadata review + license attribution in README
- [x] Log sanitization regression tests for dispatch exceptions

## Lanes
- Lane 1 (dispatch/telemetry): ✔ complete
- Lane 2 (tool agent hardening): ✔ complete
- Lane 3 (runtime config): ✔ complete
- Lane 4 (env validation/log contract): ✔ complete

## Contract
- Manager `_run_with_meta(...)`:
  - exceptions -> JSON envelope `{ok:false, kind:"dispatch_error"|"execution_error", ...}`
  - telemetry always attempted; never propagates tracebacks
  - low-signal input simplified; allow/deny enforced
- Specialty agent response shape:
  - plain string human message or structured envelope JSON
  - malformed JSON, missing args, backend unavailable -> clear error envelope/string
- `tools.py`:
  - write-through cache present for tool outputs
  - test publishers must clear `tools._tool_cache` when simulating transport errors
- Error envelope regression:
  - dispatch failures must not contain `traceback`
  - failure envelopes include `request_id` and `latency_ms`

## Telemetry
- telemetry path settable via env
- only runtime-boundary errors should fall through
- no raw exceptions written to logs in production path

## Done this session
- Hardened `agents/specialty_coding_agent.py`
- Added `scripts/validate_env.py` + `tests/test_env_validation.py`
- Added `tests/test_manager_exception_sanitization.py`
- Updated `README.md` license/attribution notes
- Updated `TODO.md`
- `69 passed`

## Known next bets / future work
- [ ] Deeper governor gating: Plan dataclass + capability registry cost-tier checks
- [ ] Optional: add lightweight CLI for `scripts/validate_env.py` if users need one-shot checks during ops
- [ ] Consider removing dead EXE/DLL blobs unless legitimately needed for OCR
