# OllamaFleet — Comprehensive Capability & Hardening Roadmap

> Target: mixed local-dev now, service-capable later.
> Primary goal: maximize agent intelligence and code hardiness.
> Scope: full multi-agent orchestration, tool safety, observability, security, and operational readiness.

---

## 1. Architecture Principles

### 1.1 Layered Agent Contract
Every agent must implement:
- `run(text: str) -> str` (sync, deterministic, no side-effects unless declared)
- `capability()` → returns `AgentCapability` (from registry)
- `health()` → `{ok: bool, detail: str}` for self-check
- `reset()` → clear transient state (ephemeral tools, temp files)

### 1.2 Manager Evolution: Router → Orchestrator
Current state: simple keyword-based router with fallback to chat.
Future state: multi-turn orchestrator with:
- **Planner step**: break complex requests into sub-goals
- **Verifier step**: validate agent outputs against constraints
- **Governor step**: apply policy/tool-access gating
- **Executor step**: dispatch to specialist agents with budget tracking
- **Reviewer step**: aggregate results, detect failures, retry or escalate

### 1.3 Message Envelope Standard
All inter-agent communication uses a typed envelope:
```python
@dataclass
class Message:
    role: str  # user|assistant|tool|system|planner|verifier|governor
    content: str
    meta: dict = field(default_factory=dict)
    tool_calls: list[ToolCall] = field(default_factory=list)
    budget_used: dict = field(default_factory=dict)
```
This enables full audit trails, replay, and debugging.

---

## 2. Agent System Upgrades

### 2.1 Core Agents
| Agent | Current | Target | Notes |
|---|---|---|---|
| `OllamaChatAgent` | Basic prompt+history | Streaming, tool-use loop, budget tracking | Add token counting, cost estimation |
| `ToolRouterAgent` | JSON parser | Schema validation, permission checks, retry | Add tool capability negotiation |
| `CodingAgent` | Delegates to chat5.22 | Self-contained code agent with sandbox | Remove external adapter dependency |
| `WebAgent` | DDG/Bing scrape | Headless browser fallback, URL allowlisting | Add robots.txt awareness |
| `TxtBotAgent` | Wraps TxtBot | PDF chunking, citation, RAG integration | Add OCR fallback |
| `MathAgent` | eval-based | Symbolic math (sympy), step-by-step | Safer evaluation |
| `FileAgent` | Read/write/list | Workspace-scoped, diff previews | Add trash/recycle bin |
| `WeatherAgent` | wttr.in | Multi-provider fallback | Cache results |
| `WikipediaAgent` | MediaWiki API | Citation extraction, related articles | Cache results |
| `BuildAgent` | Docker build | Multi-stage, resource limits, artifacts | Health checks before build |
| `PlannerAgent` | — | NEW: goal decomposition | Uses LLM reasoning |
| `VerifierAgent` | — | NEW: output validation | Unit tests, linting, typechecks |
| `GovernorAgent` | Basic alignment | Policy engine with rules + LLM heuristic | Rate limits, cost gates, PII masking |
| `ReviewerAgent` | — | NEW: result aggregation | Summarize multi-step outcomes |

### 2.2 Agent Lifecycle Hooks
Every agent gets:
- `before_run()` → can reject/modify input, check budget
- `after_run()` → can update memory, emit metrics, log results
- `on_error()` → retry, escalate, or degrade gracefully

### 2.3 Capability Registry v2
Enhance `AgentCapability`:
```python
@dataclass(frozen=True)
class AgentCapabilityV2:
    agent_name: str
    commands: tuple[str, ...]
    intents: tuple[str, ...]
    latency_class: str
    side_effect: str  # none|read|write|exec|network
    sandbox_required: bool
    permission_tags: tuple[str, ...]  # e.g. ("file:read", "network:outbound")
    retry_policy: dict  # max_retries, backoff, timeout
    circuit_breaker: dict  # failure_threshold, cooldown_sec
```

---

## 3. Tool System Hardening

### 3.1 Tool Safety Layer
All tools go through `tool_executor()`:
- **Schema validation** (args types, required fields)
- **Permission check** (caller agent’s `permission_tags`)
- **Rate limit** (per-agent, per-tool)
- **Budget check** (token/cost estimate before execution)
- **Circuit breaker** (fail after N errors, cool down)
- **Sandbox check** (if `sandbox_required`, enforce confinement)

### 3.2 Sandboxed Execution
| Tool | Sandbox Strategy |
|---|---|
| `file_read` | Workspace boundary enforced |
| `file_write` | Workspace boundary + diff preview + trash |
| `code_run` | Restricted Python sandbox (RestrictedPython or Docker) |
| `calculator` | Whitelisted math ops only (already done) |
| `web_search`/`url_scrape` | URL allowlist + timeout + robots.txt cache |
| Build tools | Docker-only, resource limits, no host mounts |

### 3.3 Tool Budgeting
- Each tool call estimates tokens/cost before execution
- Global budget per session/agent
- Hard stop when exhausted
- Prometheus metrics: `tool_executions_total`, `tool_errors_total`, `tool_latency_seconds`

### 3.4 Retry & Resilience
- Exponential backoff with jitter
- Circuit breaker pattern per tool
- Dead-letter queue for failed tool calls (store for replay)
- Health endpoint: `/health/tools` returns status per tool

---

## 4. Memory System

### 4.1 Short-Term Memory (Current)
- Ephemeral per-session `_chat_history`
- Max 40 turns
- Already implemented in `manager_agent.py`

### 4.2 Long-Term Summary Memory
- `SummaryMemory` categories: general, projects, preferences, technical, errors
- Auto-summarization every N turns
- Persist to `chat_history.simple.json` (already done)

### 4.3 Vector Memory (Chroma)
- Optional backend, graceful degradation
- Chunked retrieval for RAG
- Categories as metadata filters
- Retention: prune by age/count

### 4.4 Semantic Memory
- `AgentState` for preferences, projects, facts
- Update on significant events
- Query on session start to warm context

### 4.5 Cross-Session Memory
- Load persisted memory on session start
- Merge with in-memory state
- Privacy: optional encryption at rest (Fernet)

### 4.6 Memory Hygiene
- Automated summarization: compress old turns
- Relevance decay: older memories get lower priority
- Forgetting: user can `/forget <topic>`

---

## 5. Observability & Telemetry

### 5.1 Structured Logging
- JSON Lines (`.jsonl`) per component
- Fields: `timestamp, level, agent, route_rule, latency_ms, ok, error, meta`
- Log rotation by size/date

### 5.2 Metrics
- Counter: `requests_total{agent, route_rule, ok}`
- Histogram: `request_latency_seconds{agent}`
- Gauge: `active_sessions`, `queue_depth`
- Export via Prometheus endpoint

### 5.3 Distributed Tracing
- OpenTelemetry spans per agent/tool call
- Trace ID propagated in `Message.meta`
- Export to Jaeger/OTLP collector

### 5.4 Debug Mode
- `MANAGER_DEBUG_ROUTING=1`: print routing decisions
- Verbose agent execution: show planner steps, tool calls, verifier results
- Replay mode: save session, replay with different models/config

---

## 6. Reliability & Resilience

### 6.1 LLM Call Hardening
- Retries: connect errors, 5xx, 429 (already partial)
- Timeouts: connect + read separate, configurable
- Fallback models: try secondary model on persistent failure
- Rate limiting: respect Ollama’s concurrency limits
- Circuit breaker per Ollama instance

### 6.2 Graceful Degradation
- If Chroma unavailable → use `SummaryMemory` only
- If TxtBot missing → return install hint (done)
- If `beautifulsoup4` missing → web search returns degraded but functional result
- If Docker unavailable → build commands return diagnostic

### 6.3 Health Checks
```python
def health_check() -> dict:
    return {
        "ollama": check_ollama(),
        "chroma": check_chroma(),
        "docker": check_docker(),
        "tools": {name: tool.health() for name, tool in TOOL_REGISTRY.items()},
        "disk": check_disk_space(),
        "memory": check_memory_usage(),
    }
```

### 6.4 Session Resilience
- Auto-save state every N turns
- Recover from crashes by reloading last checkpoint
- Lock-free state updates where possible

---

## 7. Security Hardening

### 7.1 Permission Model
- Agents declare `permission_tags` in capabilities
- `GovernorAgent` enforces policy:
  - Deny `write|exec|network` by default
  - Allow on explicit user request or trusted context
  - Log all denials for audit

### 7.2 Input Sanitization
- All external inputs (web, files, user messages) sanitized
- Regex/HTML entity stripping for scraped content
- File path traversal prevention (already in `_safe_resolve_path`)
- JSON schema validation for tool calls

### 7.3 Sandbox Isolation
| Agent | Required Sandbox |
|---|---|
| `CodingAgent` | Docker or RestrictedPython |
| `BuildAgent` | Docker (already) |
| `WebAgent` | Network namespace + URL whitelist |
| `FileAgent` | Workspace root boundary |
| `ToolRouterAgent` | Applies per-tool sandbox rules |

### 7.4 Secrets & Credentials
- `.env` loaded at startup, never logged
- Mask secrets in telemetry (`***`)
- No secrets in snapshots/checkpoints

### 7.5 Audit Trail
- Every tool execution logged with agent, args, result, duration
- Sensitive operations (`file_write`, `code_run`) flagged
- Daily audit summary

---

## 8. Testing Strategy

### 8.1 Current: 28 tests, 3 suites
### 8.2 Target Coverage
- Unit: each agent/tool in isolation (mock dependencies)
- Integration: manager routing → agent → tool → result
- Contract: API stability (envelope format, capability registry)
- Resilience: network failures, timeouts, missing deps
- Security: path traversal, code injection, permission checks

### 8.3 Test Scenarios to Add
- Tool safety: `file_write` outside workspace → denied
- Circuit breaker: tool fails 5x → returns degraded message
- Memory: cross-turn context preserved across 40+ turns
- Routing precedence: `/start` + JSON tool payload → `/start`, not tool router
- Governor: deny write on read-only profile
- Streaming: partial responses render correctly
- Concurrent: two sessions don’t corrupt `_chat_history`

### 8.4 Property-Based Testing
- Use `hypothesis` for random valid/invalid tool inputs
- Fuzz the router with edge-case messages

### 8.5 Continuous Verification
- Full suite: <5 min
- Per-PR: affected tests only + lint
- Nightly: integration + resilience + security tests

---

## 9. Operational Readiness

### 9.1 Deployment Modes
1. **Local CLI** (current): `python -m agents.management_cli`
2. **Local Service**: `uvicorn` + FastAPI, single-user, port 8765
3. **Docker Compose**:
   - Ollama
   - Chroma
   - OllamaFleet API
   - Prometheus + Grafana
   - Jaeger
4. **Systemd Service** (Linux) / Windows Service: auto-restart, health checks

### 9.2 Configuration
- `config.yaml`: agent defaults, routing thresholds, budget limits
- `.env`: secrets, Ollama URL, Chroma URL
- `profiles/`: dev/staging/prod overrides

### 9.3 Health & Monitoring
- Health endpoint: `GET /health`
- Metrics: `GET /metrics` (Prometheus)
- Ready/live probes for Kubernetes

### 9.4 Backup & Recovery
- Session state: persist to disk, optional S3/Azure blob
- Memory: Chroma snapshots + summary backups
- Logs: ship to external system via webhook

---

## 10. User Experience

### 10.1 CLI Enhancements
- Streaming responses (already partially supported in `OllamaChatAgent`)
- Progress indicators for long-running tool calls
- Colored output (already partial)
- Session picker: load previous sessions
- `/help` shows context-aware suggestions

### 10.2 TUI (Ink)
- Persist across restarts
- Agent activity timeline
- Tool call details with expand/collapse
- Approval prompts for dangerous actions

### 10.3 Web Dashboard
- Conversation view
- Agent activity graph
- Memory browser
- Logs/metrics view

### 10.4 Error Messages
- Actionable: tell user what to do next
- Contextual: include relevant command examples
- Severity: info/warn/error with icons

---

## 11. Performance & Scalability

### 11.1 Caching
- Tool results: in-memory LRU (already partial)
- Web results: disk cache with TTL
- LLM responses: semantic cache (embedding similarity)

### 11.2 Parallelism
- Fan-out independent tool calls in parallel
- Async I/O for web/file tools
- `asyncio` migration target for Python 3.11+

### 11.3 Resource Limits
- Max concurrent tool executions
- Max memory per agent process
- Disk quota for workspace

---

## 12. Security & Privacy

### 12.1 Sandboxed Code Execution
- Use Docker for untrusted code
- RestrictedPython for lightweight inline code
- No shell access from code_run unless explicitly opted in

### 12.2 Network Policies
- Default deny outbound except Ollama/Chroma
- Web search through proxy with allowlist
- No raw socket access from tools

### 12.3 Data Privacy
- Optional end-to-end encryption for memory
- User data never leaves host by default
- Audit log retention with automatic purge

---

## 13. Roadmap Phases

### Phase 1: Foundation (Weeks 1-2)
- [ ] Fix routing precedence: `/start` → `/stop` (no JSON tool shadow)
- [ ] Tool safety layer + permission checks
- [ ] Circuit breaker per tool
- [ ] Expand test suite: +20 resilience/security tests
- [ ] Structured logging for all agent transitions

### Phase 2: Intelligence (Weeks 3-4)
- [ ] PlannerAgent: goal decomposition via LLM
- [ ] VerifierAgent: validate outputs
- [ ] Budget tracking: token counts per agent/tool
- [ ] Streaming UX in CLI
- [ ] Cross-agent memory query (retrieve relevant past context)

### Phase 3: Service Hardening (Weeks 5-6)
- [ ] FastAPI wrapper with auth
- [ ] Docker Compose stack (Ollama + Chroma + API + observability)
- [ ] Health checks + Prometheus metrics
- [ ] Secrets management (.env, masking)

### Phase 4: Advanced (Weeks 7-8)
- [ ] Multi-agent orchestration loops (plan → execute → verify → review)
- [ ] Plugin system for custom tools/agents
- [ ] Semantic caching for LLM responses
- [ ] Web dashboard (React + xterm.js or similar)

### Phase 5: Polish & Ecosystem (Ongoing)
- [ ] Windows installer / bootstrap script
- [ ] Documentation site (Docusaurus)
- [ ] Example workflows/profiles
- [ ] Community plugin templates

---

## 14. Risk Register & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Routing precedence bugs | Medium | High | Exhaustive tests, state machine, logging |
| Tool injection (code_run, eval) | Medium | High | Sandboxing, permission model, audit log |
| Ollama unavailability | High | Medium | Fallback models, degraded mode, health checks |
| Chroma dependency | Low | Low | Optional with graceful degradation (done) |
| Memory bloat | Medium | Medium | Pruning, summarization, retention limits |
| Docker security | Medium | High | Read-only filesystems, network isolation, resource limits |
| Test flakiness | Medium | Low | Per-test isolation, deterministic fakes, timeout caps |

---

## 15. Success Criteria

1. **Routing accuracy**: >95% correct agent selection on benchmark inputs
2. **Tool reliability**: >99% success rate after retries + circuit breakers
3. **Security**: zero host escapes from sandboxed tools in pen tests
4. **Observability**: every request traceable end-to-end in <2 min
5. **Resilience**: service recovers from Ollama/Chroma downtime without restart
6. **Test coverage**: >80% of critical paths (routing, tools, memory, security)
7. **Latency**: p95 tool response <5s (excluding model inference)

---

## 16. Immediate Next Steps (Pick Up When Ready)

1. Review this plan, adjust priorities
2. Choose Phase 1 subset to start
3. I’ll scaffold the work:
   - routing refactor plan
   - tool safety layer implementation
   - test scaffolding for resilience/security
