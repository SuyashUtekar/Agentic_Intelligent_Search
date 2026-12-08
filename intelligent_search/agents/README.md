# Knowledge Processing Agent

This package contains the framework-independent core of the Knowledge
Processing Agent. It makes bounded, context-dependent planning decisions,
validates them against trusted capability data, submits through a Knowledge
API adapter, and assesses one normalized processing-job snapshot at a time.

The local UI flow is routed through `OrchestratorAgent`: it creates a
workflow task, delegates to the Knowledge Processing Agent, and records the
task lifecycle in the SQLite `WorkflowStore`. The Knowledge Processing Agent
profiles downloaded source files, plans with LiteLLM, validates the proposal,
and builds the reviewable Knowledge create body. The local flow stops before
submission because the create endpoint contract has not been supplied.

The agent does **not** perform PDF extraction, chunking, visual processing,
consolidation, embedding, or Kafka work itself. The existing Knowledge API and
five-processor pipeline remain the execution system.

## Integration boundary

The repository currently contains handoff documents but no application source,
OpenAPI schema, database DDL, or processor client. The LiteLLM planner and a
JWT-authenticated client for the two chunking catalogue GET endpoints are
included, but the following deployment-specific pieces must be connected
before the full agent can run in the application:

- `KnowledgeTools`: authorization, file profiling, Knowledge API submission,
  and job-status normalization. `KnowledgeCatalogueClient` in
  `knowledge_catalogue.py` fetches the live chunking and embedding model
  catalogues. The local UI planning adapter wires these into the agent.
- `KnowledgePlanner`: the model integration that returns a structured
  `ProcessingPlan`. `LiteLLMKnowledgePlanner` is included and sends JSON
  chat-completion requests directly to the organization's LiteLLM HTTP API.
  The configured model or deployment alias is injected; the model output is only a proposal, and
  the agent checks it against live catalogues and trusted parameter validation.
- Durable task/checkpoint and audit persistence in the orchestration layer.

No database columns, Kafka topics, or model names are assumed here. Use current
source/configuration as the contract when adding adapters.

## Knowledge API endpoint configuration

Copy `.env.example` to `.env`, then set values from your deployment.
`KnowledgeApiSettings.from_env()` reads the Knowledge API origin and base path,
catalogue and upload paths, authentication header/scheme/token, and request timeout. The
configured origin is `https://knowledge-api-ai-platform-dev.apps.ocpvclidev.rebit.org.in` and the supplied base path is `/api/v1/knowledge`; relative paths are `/master/strategy`
and `/master/strategyParam`. Together these form
`GET https://knowledge-api-ai-platform-dev.apps.ocpvclidev.rebit.org.in/api/v1/knowledge/master/strategy` and
`GET https://knowledge-api-ai-platform-dev.apps.ocpvclidev.rebit.org.in/api/v1/knowledge/master/strategyParam`. Set the JWT in `.env` or
the process environment; the auth scheme defaults to `Bearer`. Keep only the
raw JWT in `KNOWLEDGE_API_TOKEN` (the client adds the scheme and removes a
duplicate prefix if pasted). Process environment variables take precedence
over `.env` values.

The embedding model catalogue route is configured by
`KNOWLEDGE_API_EMBEDDING_MODELS_PATH`, currently `/master/model`, resulting in
`GET https://knowledge-api-ai-platform-dev.apps.ocpvclidev.rebit.org.in/api/v1/knowledge/master/model`. The response supplies model IDs,
names, dimensions, paths, and descriptions; the UI shows model names and puts
the selected numeric `model_id` into the create request body as a string.

Uploads use `KNOWLEDGE_API_UPLOAD_PATH` (default `/api/v1/knowledge/files/upload`) directly
under the configured origin. The UI backend sends repeated multipart `files`
parts with the Knowledge JWT and parses `status`, `results`, and `failures`.
Planning downloads each stored document through
`KNOWLEDGE_API_DOWNLOAD_PATH_TEMPLATE` (default
`/api/v1/knowledge/files/download/{file_id}`) with the same JWT. The PDF bytes
are validated and rendered for multimodal LiteLLM analysis; the browser sends
only file IDs and page ranges during planning.

These settings configure where to call. Do **not** put strategy records,
parameter schemas, or their current values in `.env`; `KnowledgeCatalogueClient`
fetches both JSON arrays and derives the strategy/parameter allowlist at runtime.
The planner must select an exact integer `strategy_id` from the returned master
and use parameter names and enum values from the matching parameter response.
The adapter normalizes positive numeric IDs whether the API encodes them as JSON
integers, digit-only strings, or finite whole-number floats, and reports the response field for invalid IDs.
The API response does not specify parameter types, requiredness, or numeric
ranges, so the client does not invent those constraints. The catalogue client
is not yet wired to a deployment-specific `KnowledgeTools` adapter or the rest
of the Knowledge API lifecycle.

## LiteLLM planner setup

No LiteLLM Python package is needed. Set the organization's API URL in
`LITELLM_API_BASE`, its route in `LITELLM_CHAT_COMPLETIONS_PATH` (default
`/chat/completions`), and the approved model/deployment alias in `LITELLM_MODEL`.
If the proxy requires a key, set `LITELLM_API_KEY`; requests send it as a Bearer
token. The API must accept OpenAI-compatible chat-completion JSON, multimodal
`image_url` content, and `response_format: {"type":"json_object"}`.

```python
from intelligent_search.agents.factory import build_knowledge_processing_agent

agent = build_knowledge_processing_agent(tools=knowledge_tools_adapter)
```

The factory reads `.env` once and builds `LiteLLMKnowledgePlanner` from
`LITELLM_MODEL`, `LITELLM_TIMEOUT_SECONDS`, `LITELLM_TEMPERATURE`,
`LITELLM_API_BASE`, `LITELLM_CHAT_COMPLETIONS_PATH`, and optional
`LITELLM_API_KEY` values. Process environment values take
precedence over the local file.

The planner receives file metadata, capability schemas, and optional rendered
PDF page images as multimodal LiteLLM inputs. It proposes a document perspective
and processing settings; application-side validation and authorization remain
authoritative.

## Expected processor status normalization

The adapter maps implementation-specific processor IDs and status values into
these keys and `ProcessorStatus` values:

| Normalized key | Logical processor |
|---|---|
| `data_extractor` | Data Extractor |
| `chunking_processor` | Chunking Processor |
| `visual_intelligence_processor` | Visual Intelligence Processor |
| `data_consolidator` | Data Consolidator |
| `embedding_processor` | Embedding Processor |

The `ProcessingSnapshot.is_embedding` value must come from the persisted job
configuration, not a caller-supplied override. For embedding-disabled jobs,
the adapter should normalize the embedding stage to `skipped` or `not_started`
according to the actual job contract. It must not report processing complete
until required stages have reached terminal success and the disabled embedding
branch has been represented.

## Intended call sequence

1. Construct `KnowledgeRequest` from an authenticated user request.
2. Call `agent.plan(request)` to authorize/profile files, load live
   capabilities, obtain a candidate plan, and validate it.
3. Call `agent.submit(request, plan, idempotency_key)` to re-authorize and
   submit through the existing Knowledge API.
4. Persist the returned task/job references in durable orchestration state.
5. Call `agent.observe(job_id)` when the workflow receives a status event or
   needs a status refresh. Use the assessment to continue, wait, or escalate;
   do not blindly retry failures.

Submission should be invoked only after application policy authorizes the
requested side effect. Publication and approval remain separate governed
operations and are outside this agent's authority.
