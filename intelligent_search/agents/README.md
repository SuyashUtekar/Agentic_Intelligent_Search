# Knowledge Processing Agent

This package contains the framework-independent core of the Knowledge
Processing Agent. It makes bounded, context-dependent planning decisions,
validates them against trusted capability data, submits through a Knowledge
API adapter, and assesses one normalized processing-job snapshot at a time.

The agent does **not** perform PDF extraction, chunking, visual processing,
consolidation, embedding, or Kafka work itself. The existing Knowledge API and
five-processor pipeline remain the execution system.

## Integration boundary

The repository currently contains handoff documents but no application source,
OpenAPI schema, database DDL, or processor client. The LiteLLM planner and a
JWT-authenticated client for the two chunking catalogue GET endpoints are
included, but the following deployment-specific pieces must be connected
before the full agent can run in the application:

- `KnowledgeTools`: authorization, file profiling, live extraction/model
  catalogues, Knowledge API submission, and job-status normalization. The
  chunking catalogue client is implemented in `knowledge_catalogue.py`; wire
  its response into the `KnowledgeTools` adapter.
- `KnowledgePlanner`: the model integration that returns a structured
  `ProcessingPlan`. `LiteLLMKnowledgePlanner` is included and uses the
  LiteLLM `completion()` interface with JSON output mode. The configured model
  or deployment alias is injected; the model output is only a proposal, and
  the agent checks it against live catalogues and trusted parameter validation.
- Durable task/checkpoint and audit persistence in the orchestration layer.

No database columns, Kafka topics, or model names are assumed here. Use current
source/configuration as the contract when adding adapters.

## Knowledge API endpoint configuration

Copy `.env.example` to `.env`, then set values from your deployment.
`KnowledgeApiSettings.from_env()` reads the Knowledge API origin and base path,
catalogue paths, authentication header/scheme/token, and request timeout. The
supplied base path is `/api/v1/knowledge`; relative paths are `/master/strategy`
and `/master/strategyParam`. Together these form
`GET {origin}/api/v1/knowledge/master/strategy` and
`GET {origin}/api/v1/knowledge/master/strategyParam`. The API host/origin and
JWT still need to be supplied in the deployment environment. The auth scheme
defaults to `Bearer`.

These settings configure where to call. Do **not** put strategy records,
parameter schemas, or their current values in `.env`; `KnowledgeCatalogueClient`
fetches both JSON arrays and derives the strategy/parameter allowlist at runtime.
The planner must select an exact integer `strategy_id` from the returned master
and use parameter names and enum values from the matching parameter response.
The API response does not specify parameter types, requiredness, or numeric
ranges, so the client does not invent those constraints. The catalogue client
is not yet wired to a deployment-specific `KnowledgeTools` adapter or the rest
of the Knowledge API lifecycle.

## LiteLLM planner setup

LiteLLM must be installed and configured for the approved model on the target
machine. Provide the organization-approved LiteLLM model/deployment name when
constructing `LiteLLMKnowledgePlanner`; do not hard-code credentials in this
package. JSON output mode depends on the selected provider/model supporting the
LiteLLM `response_format` mapping, so confirm that capability in the org
deployment configuration.

```python
from intelligent_search.agents.factory import build_knowledge_processing_agent

agent = build_knowledge_processing_agent(tools=knowledge_tools_adapter)
```

The factory reads `.env` once and builds `LiteLLMKnowledgePlanner` from
`LITELLM_MODEL`, `LITELLM_TIMEOUT_SECONDS`, `LITELLM_TEMPERATURE`, and optional
`LITELLM_API_BASE` / `LITELLM_API_KEY` values. Process environment values take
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
