# Knowledge API OpenAPI Analysis

**Source:** [`api/knowledge_openapi.json`](api/knowledge_openapi.json)  
**Prior source:** [`api/knowledge_openapi_before_templates.json`](api/knowledge_openapi_before_templates.json)  
**Specification:** OpenAPI 3.1.0, Intelligent Search API v1.0.0  
**Scope:** Knowledge APIs only. This spec contains no Search or Vector Service API.

## 1. What the spec tells us

The current document describes **30 paths and 55 operations**, grouped under
file, knowledge, chunk, job, approval, template, and master-data tags. Each API operation has
an `HTTPBearer` security requirement, so calls use the bearer JWT configured
for the Knowledge API.

The Knowledge API is an appropriate **tool backend** for the agents. Agent code
should call narrow, typed adapters for the operations it needs; the LLM should
not construct arbitrary HTTP requests or receive the JWT. The API remains the
authority for access checks and side effects.

## 2. Routes by agent/tool responsibility

| Tool group | Routes in the spec | Likely role in the six-agent flow |
|---|---|---|
| Upload and source-file access | `POST /api/v1/knowledge/files/upload`, `POST /api/v1/knowledge/files/upload/internal`, `GET /api/v1/knowledge/files`, `GET /api/v1/knowledge/files/download/{fileId}`, `DELETE /api/v1/knowledge/files/delete/{fileId}` | UI/backend upload and file retrieval. Delete is a separately authorized side effect; do not offer it as a general planning tool. |
| Planning catalogues | `GET /api/v1/knowledge/master/strategy`, `/master/strategyParam`, `/master/model`, `/master/status`, `/master/filetype`, `/master/location` | Knowledge Processing Agent can read strategy, parameter and embedding catalogues. Other master reads are context-dependent. |
| Knowledge templates | `POST/GET /api/v1/knowledge/template`, `GET/PUT/DELETE /api/v1/knowledge/template/{templateId}` | User-directed reusable configuration. Detailed request/response gaps and agent boundaries are documented in [`knowledge_template_api_analysis.md`](knowledge_template_api_analysis.md). |
| Knowledge create/manage/status | `POST /api/v1/knowledge/create`, `GET /api/v1/knowledge/get`, `GET /api/v1/knowledge/verify`, `PUT /api/v1/knowledge/update?knowledgeId=...`, `PATCH /api/v1/knowledge/{knowledgeId}/file/{fileId}`, `DELETE /api/v1/knowledge/delete?id=...` | Processing Agent submits validated create; Supervisor reads `is_approved`, `is_active`, and `status` from `/get` to decide whether knowledge is searchable. Update/delete remain separate workflows. |
| Job monitoring | `GET /api/v1/knowledge/fetchJob`, `GET /api/v1/knowledge/job/{jobId}/fetchRequestParam`, `GET /api/v1/knowledge/job/{jobId}/fetchFileTaskStatus` | Supervisor can inspect job/request/per-file state after the create response supplies a job reference. |
| Job mutations/retry | `PUT /api/v1/knowledge/job/{jobId}`, `PATCH /api/v1/knowledge/job/{jobId}/file/{fileId}`, `POST /api/v1/knowledge/job/retry?jobId=...` | These modify task state or retry work. They appear intended for workflow/service control, not model-directed routine calls. Expose only with precise policy, idempotency and authorization rules. |
| Chunk data and history | `POST/DELETE/GET/PATCH/PUT /api/v1/knowledge/{knowledgeId}/chunks`, `GET /api/v1/knowledge/{knowledgeId}/chunks/{chunkId}/versions` | Checker Agent reads/updates chunks; the user confirms it approves via PUT chunks. |
| Checker approval and chunk updates | `PUT /api/v1/knowledge/{knowledgeId}/chunks`; approval state/history via `GET /api/v1/knowledge/{knowledgeId}/currentApprovalState`, `GET /api/v1/knowledge/{knowledgeId}/chunk/{chunkId}/fetchApprovalHistory`; separate feedback route `PUT /api/v1/knowledge/{knowledgeId}/chunk/feedback` | User confirms the Checker Agent performs approval through PUT chunks. Per-chunk `is_approved` and `remarks` are available in its request payload. |
| Master-data administration | `POST/PUT/DELETE` on strategy, strategyParam, status, filetype, location and model masters | Administrative operations. Do not give these write tools to planning agents. |

The operation names and casing above follow the supplied spec. In particular,
`fetchJob` and `fetchRequestParam` use camel case in their paths.

## 3. Knowledge creation contract

`POST /api/v1/knowledge/create` accepts JSON with the `CreateKnowledgePayload`
schema. Required fields are:

- `file_id`: array of `FileConfig` objects.
- `knowledge_name`: string.
- `operation`: string.
- `strategy_id`: string.

Each `FileConfig` requires a string `file_id`. `start_page` and `end_page` are
optional/nullable integers with minimum value 1. The schema does not require
that both page values be present together, or that `end_page >= start_page`;
the application should enforce those cross-field rules.

The other fields are:

- Six extraction flags (`extract_headers`, `extract_footers`,
  `extract_hyperlinks`, `extract_footnotes`, `extract_tables`,
  `extract_images`): nullable booleans, default `false`.
- `is_embedding`: nullable boolean, default `false`.
- `embedding_model_id`: nullable string.
- `is_checker`: nullable boolean, default `false`.
- `strategy_parameter`: open object (`additionalProperties: true`); the
  OpenAPI schema does not constrain its keys or value types.

The request matches the body assembled in the earlier UI design. The spec does
not define an enum for `operation`; the previously supplied business rule says
`"create"` for this scope. It also does not express the conditional rule that
an embedding model is needed only when `is_embedding` is true. Those checks
belong in backend request validation as well as any model proposal checks.

**User-supplied live success response (11 Dec 2026):** create returns
`job_id`, `knowledge_id`, `knowledge_name`, `operation`, `embeddings_present`,
`embedding_model_id`, `created_by`, `realm_name`, and `total_files`. This
confirms the create-to-monitor handoff: retain `job_id` for Supervisor polling
and `knowledge_id` for subsequent validation/search lifecycle. The OpenAPI
response schema is still empty, so the live example should be added to the API
spec by its owner.

## 4. Upload and download details

Both upload routes accept multipart form data with a required `files` array of
binary file parts. The response schema requires `status` and `results`; each
result requires `file_id`, `file_name`, and `file_ver_id`. `failures` is
nullable/optional in practice and has `{file, error}` entries.

There are two contract mismatches to account for:

1. The spec documents upload as HTTP `200`; the successful live response
   previously supplied by the user showed `201`. The client can accept either
   successful 2xx response, while the API owner aligns the OpenAPI.
2. The user confirms download returns HTTP 200 raw `application/pdf` bytes
   with a `Content-Disposition: attachment` filename. The OpenAPI still
   incorrectly describes `201 application/json` with an empty schema. Align
   the spec and confirm version-selection behavior when multiple versions
   exist.

`GET /api/v1/knowledge/get` is the knowledge listing/status read. The user-
supplied response has `status`, `msg`, `total_records`, and `data`, where
`data` contains `next_cursor` and `knowledges`. Items include knowledge ID/name,
document and chunk counts, embedding/strategy information, extraction flags,
chunk parameters, mapped files, `is_approved`, `is_active`, `status`, and
`job_status_id`. The supplied example is `status: "under_review"`,
`is_approved: false`, `is_active: false`, and `job_status_id: 2`. Treat the
returned active state as authoritative: knowledge is searchable only when
`status` is active (and `is_active` is true). The OpenAPI response schema is
empty and should be updated with this example. Its query parameters include
`is_approved`, name/file filters, cursor, limit and sort; it does not currently
document `knowledge_id` or `is_active` filtering.

The Checker Agent uses `PUT /api/v1/knowledge/{knowledgeId}/chunks`. The
OpenAPI request body is `UpdateChunkRecordSchema` with `chunk_record_list`;
each record can contain `chunk_id`, nullable `is_approved`, nullable
`is_embedded`, and nullable `remarks`. This differs from
`PUT /api/v1/knowledge/{knowledgeId}/chunk/feedback`, which stores versioned
feedback in `chunks_feedback`. **User clarification:** knowledge remains
`under_review` until every chunk is approved. When all chunks are approved,
the complete knowledge becomes approved; embedding then runs when enabled,
followed by activation. If embedding is disabled, activation follows complete
approval. The Checker Agent should track approval coverage across the whole
chunk set. The Orchestrator checks `/api/v1/knowledge/get` and treats the
knowledge as searchable only at active. The approval response schema is empty,
so add a live example.

`GET /api/v1/knowledge/files` has a typed `ListFilesResponse` with `files`,
`total_documents`, `limit` (default 20) and `next_cursor`. File items expose
`file_id`, `file_name`, `type`, `file_size` and `created_at`.

## 5. Job tracking and status contract

`GET /api/v1/knowledge/fetchJob` supports optional filters: `status_id`,
`sort` (`Asc` or `Desc`, default `Desc`), `cursor`, `limit` (default 20),
`job_id`, `knowledge_name`, `created_at`, and `created_by`.

The spec includes these additional operations:

- `GET /api/v1/knowledge/job/{jobId}/fetchRequestParam`
- `GET /api/v1/knowledge/job/{jobId}/fetchFileTaskStatus` with optional
  `offset`, `limit`, and `file_id`
- `POST /api/v1/knowledge/job/retry?jobId=...`

`UpdateJobSchemaPayload` names task status IDs for file download, data
extraction, chunking, visual intelligence, data consolidation, whole-job
status, index creation and embedding creation. IDs are integers constrained
to `1..9`. `UpdateFileJobPayload` contains the per-file stages through data
consolidation. The supplied status examples provide stage labels such as
`pending`, `success`, and `failed`. The user confirms the runtime `fetchJob`
`status_id` field is a string label (for example, `in_progress` or `failed`).
The separately supplied numeric mapping (1=`not_started`, 2=`in_progress`,
3=`Success`, 4=`Failed`) is not the wire representation of
`fetchJob.status_id`; use the string values when interpreting fetched job
records.

**User-supplied live `fetchJob` response (11 Dec 2026):** the envelope is
`status`, `msg`, `total_records`, and `data`; `data` has `next_cursor` and a
`jobs` array. Job records include `id`, `knowledge_id`, `knowledge_name`,
`status_id`, `operation`, `realm_name`, remarks, per-stage statuses, timestamps,
`visual_intelligence`, and `embedding`. The example shows whole-job labels
`in_progress`/`failed`, stage labels `pending`/`success`/`failed`, and nullable
optional stages. This confirms job linkage and the data needed for polling.

**User-supplied business lifecycle:** runtime `fetchJob.status_id` is a string
such as `in_progress` or `failed`; the previously mentioned numeric mapping is
not its wire representation. Knowledge becomes searchable only when the
knowledge listing reports `status: "active"` and `is_active: true`. The
Checker Agent approves through the PUT chunks endpoint; embedding runs after
approval when enabled, and activation follows embedding (or approval when
embedding is disabled). Do not equate a finished processing stage with active
searchability.

The status format and active-state read API are now confirmed. The OpenAPI
still has empty response schemas for `fetchJob`, `fetchRequestParam`,
`fetchFileTaskStatus`, and retry; promote the supplied examples and obtain
examples for the latter three and failures before implementing complete typed
monitoring/recovery. The current supplied knowledge example is under review;
a representative active-state example remains useful to verify the final
transition.

## 6. Approval and chunk APIs

The Checker Agent approval route `PUT /api/v1/knowledge/{knowledgeId}/chunks`
accepts `chunk_record_list` with per-chunk `chunk_id`, `is_approved`,
`is_embedded`, and `remarks`. The separate `PUT
/api/v1/knowledge/{knowledgeId}/chunk/feedback` uses a `chunks_feedback` map
with versioned approval/remarks entries; the key convention is unspecified.
Approval state/history responses are untyped.

Chunk create/update operations reference payloads such as `chunk_data_list`,
`chunk_record_list`, and `chunk_id_list`; nested item schemas are not fully
constrained. These are not needed for the first Orchestrator and Knowledge
Processing Agent milestone. Treat them as future Knowledge Validation or
maintenance tools, subject to verified examples and authorization policy.

## 7. Spec quality and open questions

The OpenAPI is a useful route/request inventory, but it is not yet sufficient
to implement the complete lifecycle without assumptions:

1. Promote the supplied create and fetch-job examples into typed OpenAPI
   responses; add examples for fetch request parameters, per-file statuses,
   active/searchable knowledge, and failures.
2. Align download's OpenAPI with HTTP 200 `application/pdf` and document
   version-selection behavior.
3. Resolve upload's documented `200` versus observed `201` discrepancy.
4. Record the confirmed string `fetchJob.status_id` values in a typed response
   schema; the numeric status mapping is separate from that response field.
5. Define create idempotency, retry behavior, and status mutation semantics.
6. Complete template success examples and ownership/visibility behavior.
7. Search API gaps are tracked in `search_api_openapi_analysis.md`; no separate
   Vector Service contract is needed for the API-only agent boundary.

## 8. Initial agent tool mapping

- **Orchestrator/Supervisor:** `fetchJob`, job request/file-status reads, and
  `GET /api/v1/knowledge/get`; reconcile stage progress with `is_approved`,
  `is_active`, and `status` before declaring knowledge searchable.
- **Knowledge Processing Agent:** read strategy/parameter/model masters;
  list/get a template when the user selects it; receive uploaded file IDs;
  download/profile files; validate and submit the create body only after a
  reviewed/accepted plan and known create semantics. Saving/updating/deleting
  templates requires explicit user-directed tools.
- **Checker Agent:** read job/file/chunk evidence, evaluate it, and submit
  per-chunk approvals through `PUT /api/v1/knowledge/{knowledgeId}/chunks`.
  The Orchestrator verifies the resulting knowledge state via `/get`.
- **Human/backend workflows:** uploads, deletions, master-data writes, job
  status writes, retries, chunk edits and approval feedback, with narrow
  authorization and audit controls.

This mapping assigns API operations to controlled tools. It does not make the
API itself an agent, nor does it grant an agent all operations in the spec.
