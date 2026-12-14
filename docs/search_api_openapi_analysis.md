# Search API OpenAPI Analysis

**Source:** [Search API OpenAPI](../api_specs/search_openapi.json)
**Specification:** OpenAPI 3.1.0, Intelligent Search API v1.0.0
**Scope:** 11 application-facing Search API operations. The spec has no `servers` entry, so the API origin must be configured separately.

## 1. Agent tool boundary

Agents call the **Search API**. The Search API owns any internal calls to
Vector Service, Elasticsearch, or other retrieval infrastructure. Do not add
direct Vector Service or Elasticsearch tools to the agents.

All 11 operations declare `HTTPBearer` authentication. Keep the JWT in the
backend/API adapter; never pass it to an LLM or browser-side agent logic.

## 2. Routes and likely use

| Method and route | Purpose | Agent/tool boundary |
|---|---|---|
| `POST /api/v1/search/config/save` | Create a Search configuration; returns 201 | Side effect. Agent may prepare a proposal; save only after user/policy approval. |
| `PUT /api/v1/search/config/update` | Update a config by body field `id` | Side effect; explicit authorization and complete validation required. |
| `GET /api/v1/search/config/get/{configId}` | Retrieve one Search configuration | Read tool for planning/execution. |
| `GET /api/v1/search/config` | List/filter configs | Read tool. Filters include config ID/name, query type, knowledge name, created time, status, sort, cursor and limit. |
| `DELETE /api/v1/search/config/delete/{configId}` | Delete a config | Explicit user/admin action; not an autonomous planner tool. |
| `GET /api/v1/search/knowledge_params/{knowledgeName}` | Read search-relevant parameters for a knowledge name | Read tool; response schema is open and needs a real example. |
| `POST /api/v1/search/config/action/{searchId}` | Checker action | Administrative approval action (`approve` or `sent_back`); must remain human/policy-authorized. |
| `POST /api/v1/search/query/test` | Test retrieval from a supplied knowledge/query configuration | Bounded test/evaluation tool; request uses `TestSearchRequest`. |
| `POST /api/v1/search/query/test/checker` | Execute a test query in checker context | Checker-scoped tool; body uses `ActualSearchRequest`. |
| `POST /api/v1/search/query` | Execute a production query with saved config | Retrieval tool after config and knowledge authorization are checked. |
| `GET /api/v1/search/dropdown_values` | Retrieve query-type UI values | Read-only UI support; response is untyped in OpenAPI. |

This API includes Search configuration and query execution. It does not define
a separate natural-language agentic-search orchestration endpoint; the
Supervisor and specialist agents would coordinate by calling these existing
operations through backend tools.

## 3. Search configuration contract

`SaveSearchConfigRequest` requires `query_type`, `match_count`, `search_name`,
and `knowledge_id`.

- `query_type`: `lexical`, `semantic`, `hybrid`, or `custom`.
- `match_count`: integer greater than 0 and at most 1000.
- `threshold`: nullable number from 0 through 1.
- `text_field_to_search`: either `text` or null.
- `embedding_field_to_search`: either `embedding` or null.
- `collapse_field`: `doc_id`, `doc_name`, or null.
- `return_fields`: string array.
- `filter_fields`: JSON object; description says reserved `text` and
  `embedding` keys are forbidden, but the schema does not encode that rule.
- `filter_on_methods`: nullable array containing `lexical` and/or `semantic`.
- `custom_query`: nullable arbitrary JSON object.
- `search_name`: 1–50 characters; description says unique.
- `knowledge_id`: 1–50 characters.
- `search_description`: optional nullable string up to 500 characters.

`UpdateSearchConfigRequest` requires only the primary `id`; its other fields
are optional. Validate the resulting full configuration after merging an
update, especially query-type-specific fields.

`GET /config` supports `query_type` values above and statuses `active`,
`sent_back`, and `approval_pending`; sort is `Asc`/`Desc`; limit is 1–100,
default 20. `SearchConfigurationItem` describes list item fields such as
`search_id`, `search_name`, `knowledge_id`, `knowledge_name`, query type,
status, creator and timestamp, but the `ListSearchConfigResponse` itself is
an open object in the spec.

## 4. Test and production query contracts

### Test query

`POST /api/v1/search/query/test` requires `knowledge_id`, `query_type`, and
`match_count`. It can also receive a query, threshold, allowed text/embedding
fields, collapse field, return fields, filters, filter methods and custom
query. It is suitable for testing a proposed configuration, subject to the
API's authorization and cost limits.

### Production query

`POST /api/v1/search/query` requires `search_config_id`. `query` is nullable
(the description permits omitting it for static custom structural searches)
and `filter_field_values` is an object of runtime filter values. This means
production retrieval is based on a saved configuration; the agent should
select an authorized config and supply runtime inputs rather than inventing
retrieval settings on every call.

`POST /api/v1/search/query/test/checker` uses the same
`ActualSearchRequest` shape and is distinct from the general test endpoint.

## 5. Checker and configuration lifecycle

The list API documents config statuses `active`, `sent_back`, and
`approval_pending`. The checker action accepts only `approve` or `sent_back`,
with optional remarks. Its response is an open object. The agent may summarize
and recommend a checker decision, but the approval tool must require the
authorized checker identity/policy and should not be autonomously called by
the same agent that created the config.

## 6. OpenAPI gaps and inconsistencies

1. **No API origin:** there is no `servers` field. Confirm whether the Search
   API uses the same host as Knowledge or a different host.
2. **Generic response schemas:** create/update/get/list/delete config,
   knowledge params, checker action, and all query responses are declared as
   open objects (`additionalProperties: true`) without their actual fields.
   `SearchResult` exists (`id`, `match_score`, `raw_metadata`) but is not
   connected to `SearchResponse`; provenance/citation fields are therefore
   not contractually defined here.
3. **`filter_on_methods` casing mismatch:** save/test use lowercase
   `lexical`/`semantic`; update uses uppercase `Lexical`/`Semantic`.
4. **Reserved filter keys:** descriptions prohibit `text` and `embedding` in
   `filter_fields`, but the JSON schema allows arbitrary keys. Confirm runtime
   validation and enforce in the backend tool adapter.
5. **Query-type conditional rules:** schema descriptions imply different
   fields for lexical/semantic/hybrid/custom, but do not provide complete
   conditional schemas. Confirm required fields per query type and whether
   semantic modes require embeddings.
6. **Custom DSL:** `custom_query` is an arbitrary JSON object described as raw
   index/query DSL. Do not let an LLM pass unrestricted DSL; validate against
   an approved query schema or predefined templates.
7. **Checker identity:** the action route takes `searchId` and action, but the
   spec does not define the authenticated checker role or separation-of-duties
   rule.
8. **Knowledge discovery:** `GET /knowledge_params/{knowledgeName}` is
   available, but its response is untyped. The spec does not show a dedicated
   endpoint for listing all eligible/searchable knowledge; confirm whether to
   use Knowledge API discovery or approved Search config listing.

## 7. Initial mapping to agents

- **Supervisor:** route search requests and track task state. The current spec
  does not expose an asynchronous Search task/status endpoint.
- **Query Understanding & Planning Agent:** read authorized saved configs and
  knowledge parameters; select an accessible knowledge/config; produce a
  constrained plan for review/execution.
- **Retrieval Optimization Agent:** test a proposed config through
  `/query/test`, then use `/query` with an authorized `search_config_id` for
  production retrieval. Search API performs the underlying retrieval.
- **Answer Generation & Evaluation Agent:** consume the Search response and
  cite source/page metadata only if present; response examples are needed to
  confirm those fields.
- **Human/policy-controlled actions:** save/update/delete configs and checker
  approve/sent-back actions.

No agent gets direct Vector Service, Elasticsearch, or Search API credentials
outside the backend tool adapter.
