# Phase 2 — Common Agentic Foundation

**Status:** In progress. Initial shared contracts and local runtime foundation
are implemented; Phase 2 exit criterion is not yet met.

Phase 2 creates the common runtime that every specialist agent will use. It
keeps agent inputs and outputs typed, stores workflow progress outside model
conversation history, restricts tools through backend authorization, and
provides a single HTTP adapter for the organization's LiteLLM endpoint.
The product target is an application-level agentic task workspace: Phase 3
will connect this foundation to a Supervisor that adapts the user's journey
and reports progress through task events.

## Implemented in this increment

| Plan step | Current implementation | Remaining in this step |
|---|---|---|
| 2.1 Standard request/response | Versioned Pydantic `AgentRequest`, `AgentResponse`, execution limits, decisions, metrics, errors and human-action contracts | Freeze agent-specific input/output schemas and examples after the Supervisor and first specialist contracts are agreed |
| 2.2 Shared components | Agent protocol and bounded runner; typed allow-listed tool registry; backend grant checks for read/write tools; metadata-only tool audit sink with SQLite event-store adapter; versioned prompt registry; LiteLLM OpenAI-compatible HTTP client; strict structured-output parser; retry/timeout policy helpers; trace context | Enforce tool/token/cost budgets end-to-end; define the initial prompt catalog; add HTTP error normalization and service lifecycle wiring |
| 2.3 Persistent workflow state | SQLite store implemented with SQLAlchemy ORM models and ORM queries, optimistic revisions, allowed workflow transitions, task snapshots, budget counters and append-only execution/tool audit events | Add list/recovery queries, schema migrations, retention policy, and production database selection before multi-instance deployment |
| 2.4 Tool permissions | Tool definitions carry side-effect class, agent allowlist and optional scope; authorizer denies writes unless backend context explicitly grants the tool | Bind grants to authenticated user/realm policy and the Knowledge/Search API adapter contracts |

## Runtime boundaries

- The LiteLLM client makes HTTP requests to the configured OpenAI-compatible
  `/chat/completions` endpoint. No LiteLLM Python package is installed or
  imported.
- Agents receive only tool definitions assigned to them. Write tools require
  a backend-issued grant; prompt text cannot grant authorization.
- Tool audit records contain task/run/agent/tool identifiers, input field
  names, outcome, timing, and correlation ID. They do not record tool argument
  values or document content.
- Workflow state persists references and decision metadata, not raw source
  documents. API calls and domain agents are not implemented in this phase.
- SQLite provides durable local development state. Use a shared production
  database before running multiple application instances.
- Persistence code uses SQLAlchemy ORM models and ORM queries. Do not add
  handwritten SQL strings to application code.

## Files

- `intelligent_search/core/contracts.py` — shared versioned Pydantic contracts.
- `intelligent_search/core/runner.py` — bounded agent invocation and state
  updates.
- `intelligent_search/core/state_store.py` — ORM-based SQLite task state and event log.
- `intelligent_search/database/models.py` — SQLAlchemy ORM table mappings.
- `intelligent_search/core/tools.py` — typed registry, authorization and audit.
- `intelligent_search/core/structured_output.py` — strict JSON/schema parser.
- `intelligent_search/core/llm.py` — organization LiteLLM HTTP adapter.
- `intelligent_search/core/settings.py` — environment-backed settings.
- `intelligent_search/core/prompts.py` — versioned prompt registry.
- `intelligent_search/core/policies.py` — bounded retry and timeout helper.
- `intelligent_search/core/observability.py` — correlation/trace context.
- `intelligent_search/core/human_review.py` — human-action interface.
- `pyproject.toml` — project and `uv` dependency declaration.

Set the organization's LiteLLM URL, deployed model name and optional key in
the existing `.env` (or prepare a local `.env` from `.env.example`). Knowledge
and Search API credentials and adapters will be introduced with their
respective tool implementation, not passed to the model gateway.

Dependencies are declared in `pyproject.toml`; prepare the environment with
`uv sync`. The project does not install the LiteLLM Python package.

## Still needed to exit Phase 2

1. Enforce tool/token/cost budgets end-to-end across the runner and tool
   registry (the shared response metrics and persisted counters are present).
2. Complete agent-specific schemas and establish an initial prompt catalog.
3. Connect authorization context to authenticated user, realm and project
   scope instead of caller-provided values.
4. Define retryable error normalization and application startup/shutdown.
5. Demonstrate an approved tool call producing schema-valid output and
   persisted state. Do not use guessed Knowledge/Search API contracts for this
   foundation demonstration.

Phase 1 API details that are not blocking common contracts remain recorded in
[`phase_1_current_platform_analysis.md`](phase_1_current_platform_analysis.md)
and are deferred until API-specific tool work begins.
