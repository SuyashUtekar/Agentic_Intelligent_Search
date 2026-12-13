# Phase 1 — Current Intelligent Search Platform Analysis

**Status:** In progress; repository and user-supplied contracts inventoried on 9 December 2026.  
**Purpose:** Establish which platform facts are verified, supplied, implemented in this local Agentic IS prototype, or still unknown before extending the agent workflow.

> **Cleanup note:** The local prototype source described below was removed at
> the user's request on 9 December 2026. This document records the prototype
> and Phase 1 findings as a historical analysis; it does not describe code
> that is currently present in the repository.

## 1. Evidence labels

- **In repository:** Present in this Agentic IS project and inspectable in source.
- **User supplied:** Contract or architecture shared in the conversation; not checked against the organization's live OpenAPI or implementation.
- **Not supplied:** A contract needed by the stepwise plan but not present in this repository or supplied material.
- **Prototype only:** Local implementation that demonstrates behavior and is not evidence of a production platform contract.

The source files for the existing organization Knowledge and Search services are not in this repository. This is an Agentic IS integration prototype, not a source audit of those services.

## 2. Previous prototype boundary (removed)

The local request path currently works as follows:

```mermaid
flowchart LR
    UI[Browser UI] -->|Upload PDFs| APP[Local FastAPI]
    APP -->|POST upload with JWT| KAPI[Knowledge API]
    UI -->|file IDs, ranges, options| APP
    APP --> ORCH[Orchestrator Agent]
    ORCH -->|delegate plan| KPA[Knowledge Processing Agent]
    KPA -->|GET stored PDF by file_id| KAPI
    KPA -->|multimodal plan request| LLM[Organization LiteLLM / Qwen]
    KPA -->|validated plan and request body preview| UI
    ORCH --> DB[(Local SQLite task store)]
    UI -->|GET task status| APP
```

**Historical prototype:** the implementation included local upload, capability, plan and task-status routes; an Orchestrator Agent and SQLite task store; Knowledge Processing planning and request-body preview; and a LiteLLM HTTP planner. That prototype source was removed at the user's request. Phase 2 common foundation modules have since been started under `intelligent_search/core`; they do not yet implement those routes, domain agents, or Knowledge/Search integrations. The local `.env` is retained.

**Prototype boundary:** the local UI flow ends at a validated, reviewable request body. It does not submit knowledge creation, call `fetch_job`, dispatch or monitor the five processors, or run Search. The local SQLite database is not a production workflow store.

## 3. Knowledge API inventory

Base origin and prefix were supplied as `https://knowledge-api-ai-platform-dev.apps.ocpvclidev.rebit.org.in` and `/api/v1/knowledge`. The JWT is read from local environment configuration.

| Capability | Supplied contract | Current prototype use | Evidence / gaps |
|---|---|---|---|
| Chunking strategy master | `GET /api/v1/knowledge/master/strategy` | Read-only planning tool candidate | OpenAPI says array but leaves item schema empty; user supplied a sample with IDs/names/descriptions |
| Strategy parameters | `GET /api/v1/knowledge/master/strategyParam` | Read-only planning tool candidate | OpenAPI leaves array item schema empty; user supplied a sample. Types, requiredness and numeric ranges remain unspecified |
| Embedding models | `GET /api/v1/knowledge/master/model` | Read-only planning tool candidate | OpenAPI response schema is empty; user supplied a model-list sample |
| File upload | `POST /api/v1/knowledge/files/upload`; multipart `files` array of binary parts; `UploadResponse` contains status/results and nullable failures | UI/backend upload tool | User supplied successful live response showed HTTP 201; OpenAPI says 200. Both statuses should be reconciled |
| File download | `GET /api/v1/knowledge/files/download/{fileId}` | Agent file retrieval tool candidate | User confirms HTTP 200 raw `application/pdf` with attachment filename; OpenAPI still incorrectly says 201 JSON. Version selection is unknown |
| Create knowledge | `POST /api/v1/knowledge/create`; typed `CreateKnowledgePayload` | KPA submission tool candidate; no code currently | User supplied success example confirms `job_id`, `knowledge_id`, operation, realm, embedding and file-count fields; OpenAPI response remains empty and idempotency is unknown |
| Job fetch/status | `GET /api/v1/knowledge/fetchJob`; job and status filters; plus per-job request-param and file-task status routes | Orchestrator monitoring tool candidates | User supplied fetch-job envelope/job record; string `status_id` and `job_id` to `knowledge_id` linkage are confirmed. Per-file/request-param response examples remain open |
| Job retry and state updates | `POST /api/v1/knowledge/job/retry?jobId=...`, `PUT /job/{jobId}`, `PATCH /job/{jobId}/file/{fileId}` | Privileged, policy-gated workflow tools only | Request status field names are present; retry semantics and status ID mapping are not documented |
| Knowledge publication/searchability | `GET /api/v1/knowledge/get` returns knowledge status fields including `is_approved`, `is_active`, `status`, and `job_status_id` | Checker Agent approves via `PUT /api/v1/knowledge/{knowledgeId}/chunks`; Supervisor polls `/get` | User confirms every chunk must be approved before the knowledge-level status leaves `under_review`; embedding then runs if enabled, followed by active. Supplied `/get` example is under review, not active |
| Knowledge chunks / approvals | Chunk CRUD/history and approval-history/feedback routes are in OpenAPI | Future validation/maintenance tools | Several success schemas are empty; feedback map key convention and human approval policy need confirmation |
| Knowledge templates | `POST/GET /api/v1/knowledge/template`, `GET/PUT/DELETE /api/v1/knowledge/template/{templateId}` | User-directed reusable configuration preset | User confirms template-based `extract_footnotes` is solved; supplied OpenAPI snapshot still omits it and success response schemas remain empty; see [template API analysis](knowledge_template_api_analysis.md) |

The full route, schema, agent-tool mapping and OpenAPI quality review is in
[`knowledge_api_openapi_analysis.md`](knowledge_api_openapi_analysis.md). The
current source specification is preserved at [`api/knowledge_openapi.json`](api/knowledge_openapi.json); the earlier version is retained as [`api/knowledge_openapi_before_templates.json`](api/knowledge_openapi_before_templates.json).

### Supplied chunking values

The strategy catalogue contains IDs 1, 2, 3, 5, 6, 7, 8 and 12 (Section-Wise, Paragraph, Recursive, Sliding-Window, Fixed-Character, Fixed-Token, CDTA and Entity). The parameter sample defines parameters for IDs 2, 3, 5, 6 and 7 only. It does not define user-configurable parameters for IDs 1, 8 or 12. The implementation must use live responses rather than treating the sample as a permanent catalogue.

## 4. Processor and infrastructure inventory

The stepwise plan describes this dependency:

```text
Data Extractor (calls external PDFLens)
    ├── Chunking Processor ─────────┐
    └── Visual Intelligence Processor ─┴─> Data Consolidator
                                              └─> Embedding Processor when is_embedding=true
```

**User supplied design / not source verified:** the sequence and parallel branch dependency are represented in the plans and prior handoff. The current Agentic IS source does not contain the processor services or their Kafka integration.

**Agent boundary:** Agents call only application-facing Knowledge and Search APIs. The Knowledge API owns dispatch of the five processors; processor services, Kafka, Oracle, MinIO, Elasticsearch, PDFLens and embedding infrastructure are not direct agent tools.

The user has supplied a fetch-job example with download, extraction, chunking,
visual-intelligence, consolidation, index and embedding stages, plus the
whole-job mapping 1=not_started, 2=in_progress, 3=Success, 4=Failed. The user
confirms the runtime `status_id` field is a string label such as `in_progress`
or `failed`; interpret fetched jobs using those string values. Typed API
responses and an active-state read example remain needed before full Supervisor
implementation.
Kafka topics, processor events, DDL and object-store layouts are internal
operational context and are deferred unless an exposed API cannot provide the
job lifecycle behavior required by the application.

No direct processor, Oracle, MinIO, Kafka, Elasticsearch, PDFLens or Vector
Service tools should be added to the agents. The Knowledge and Search APIs
own those underlying integrations; agent work stops at their application-facing
contracts.

## 5. Search API inventory

The supplied OpenAPI is copied to [`api/search_openapi.json`](api/search_openapi.json) and summarized in the [Search API analysis](search_api_openapi_analysis.md). It documents 11 application-facing operations for Search configuration CRUD/listing, knowledge parameters, checker actions, test/production queries, and dropdown values. Production search takes a saved `search_config_id`; the test route accepts configuration parameters. Agents call these Search APIs only; Vector Service and Elasticsearch remain internal.

**Phase 1.2 is partially analyzed.** The request contracts and route inventory are available. Do not implement response parsing or retrieval against assumptions: important response schemas are generic, the API origin is absent, and authorization/filter semantics need confirmation. No separate Vector Service contract is needed for the agent tool boundary.

## 6. Phase 1 checklist

| Step | Status | What is known / what closes it |
|---|---|---|
| 1.1 Knowledge APIs | **Partial; clarified** | User supplied create/fetch-job/download examples and active/searchable lifecycle. Remaining: encode responses in OpenAPI; examples for request-param/per-file/active states; template responses; upload status mismatch; version selection/idempotency. |
| 1.2 Search APIs | **Partial** | Supplied OpenAPI documents 11 routes and request contracts. Still need API origin, representative success/error payloads, query-type conditional rules, access-filter semantics, and result/provenance fields. See Search API analysis. |
| 1.3 API-owned processing | **Partial; API-level only** | Create returns job/knowledge IDs; fetchJob shows stages; Checker Agent approves via PUT chunks; `/get` reports active state. All-chunks-before-approved rule is now confirmed; still need a live approval response and representative active `/get` record. Direct processor/Kafka contracts are deferred and are not agent tools. |
| 1.4 Infrastructure boundary | **Sufficient for current scope** | Agents will use Knowledge and Search APIs only. Internal Oracle/MinIO/Kafka/Elasticsearch/PDFLens contracts are not a Phase 1 blocker unless an API gap requires them. |

**Phase 1 exit criterion is not yet met:** user examples now clarify Knowledge create/fetch-job/download and `/get` responses, job status serialization, Checker Agent approval route, and the searchable/active lifecycle. Typed API responses, approval request/response examples, template examples, and Search API origin/response examples and behavior remain open. Processor internals are not required for the current API-only agent boundary. Treat prototype notes as historical while collecting the missing API contracts.

## 7. What the next implementation step will build

After Phase 1 contracts are collected and recorded, follow the supplied plan in order: define versioned agent request/response schemas, explicit statuses, tool boundaries and durable workflow state; then implement Supervisor routing and job monitoring; then connect Knowledge Processing to the confirmed create and job APIs.

For learning, the key boundary is: **agents choose and coordinate through Knowledge and Search APIs; those APIs own service and processor execution.** A model proposal is not authorization, a request-body preview is not a submitted create operation, and a successful API response is not proof that knowledge is searchable.

## 8. Phase 1 remaining actions by owner

| Owner | Pending action | Why it is needed |
|---|---|---|
| User / API owner | Provide a live Checker Agent PUT chunks request/response and a representative active `/get` record; clarify whether chunk approvals are submitted in one or multiple calls. The all-chunks-required rule is confirmed. | Verify the checker-to-searchable transition and how the Supervisor should confirm it. |
| User / API owner | Provide Search API base origin and representative success/error responses for config save/get/list and test/production query; clarify supported query-type fields, runtime filter rules, and result/source-page fields. | Search OpenAPI lacks a server origin and has mostly generic response bodies; these details are needed for a correct Search tool contract. |
| User / API owner | Confirm file-version selection for download; align documented upload success code (200 vs observed 201), download response (200 PDF vs current OpenAPI 201 JSON), `/get` response, and template OpenAPI snapshot (`extract_footnotes` is solved in the live flow). Provide template success examples if available. | Close known live/OpenAPI discrepancies and version/template behavior. |
| Assistant | **Completed this turn:** update Knowledge and Search analyses, plans, Phase 1 status, and project ZIP with the supplied examples; preserve the API-only tool boundary. | User-provided clarifications are now recorded. |
| Assistant | After the remaining contracts arrive, reconcile them into a single implementation-ready API/workflow specification and identify any remaining blockers before code implementation. | Avoid building against guessed response formats or lifecycle transitions. |

**Already clarified by the user:** create returns both `job_id` and
`knowledge_id`; fetchJob is cursor-paginated and uses string status labels; file
download is HTTP 200 PDF bytes; Checker Agent approval uses PUT
`/api/v1/knowledge/{knowledgeId}/chunks`; `/api/v1/knowledge/get` returns
`is_approved`, `is_active`, and `status`; template `extract_footnotes` is
solved; knowledge is searchable only at active, after approval and (when
requested) embedding. The all-chunks-required rule is now confirmed; remaining Knowledge lifecycle
evidence is a live approval response and active-state example.
