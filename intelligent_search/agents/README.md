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
OpenAPI schema, database DDL, Knowledge API adapter, or processor client. The
LiteLLM planner is included, but the following deployment-specific pieces must
be connected before this agent can run in the application:

- `KnowledgeTools`: authorization, file profiling, live extraction/chunking/
  model catalogues, exact chunk-parameter validation, Knowledge API submission,
  and job-status normalization.
- `KnowledgePlanner`: the model integration that returns a structured
  `ProcessingPlan`. `LiteLLMKnowledgePlanner` is included and uses the
  LiteLLM `completion()` interface with JSON output mode. The configured model
  or deployment alias is injected; the model output is only a proposal, and
  the agent checks it against live catalogues and trusted parameter validation.
- Durable task/checkpoint and audit persistence in the orchestration layer.

No endpoint paths, database columns, Kafka topics, or model names are assumed
here. Use current source/configuration as the contract when adding adapters.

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

The planner receives file metadata and capability schemas, not extracted
document text. It returns settings only; application-side validation and
authorization remain authoritative.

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
