# Agentic Intelligent Search

## A Human-Centred Business and Implementation Guide

**Purpose:** Bring the current business requirements, platform/API analysis,
architecture and implementation plan into one reader-first explanation.

**Status snapshot:** The Knowledge and Search API contracts are partly
documented from user-supplied OpenAPI files and examples. The shared runtime
foundation is in progress. The goal-driven workspace and real Knowledge/Search
agent integrations are not yet implemented.

## In one minute

Agentic Intelligent Search (Agentic IS) is the next version of Intelligent
Search. A person states a goal in ordinary language. The application works out
what information is missing, chooses which specialist agent and API tool to
use, checks the result, and decides what should happen next. The person can
see the plan, answer questions, review proposals and approve actions.

There are two business areas: **Knowledge** prepares information so it can be
searched; **Search** finds and explains relevant information. A shared
**Supervisor Agent** coordinates both. Agents use only the application-facing
Knowledge and Search APIs. Those APIs continue to run the established
processing and retrieval infrastructure.

The application is agentic because it can adapt its plan after it sees the
request and the results of real tool calls. Uploading files, validating an API
request, enforcing permissions, processing documents and running a query stay
controlled operations. A model recommendation is never proof that an action
is valid or authorized.

## 1. What changes for the user

Current Intelligent Search asks people to know which configuration and search
steps to perform. Agentic IS starts with the desired outcome and brings up
structured choices only when they are useful.

Examples:

- “Make these reports searchable.” The application profiles the files,
  recommends a supported extraction and chunking configuration, validates it,
  and asks the user to review the create request.
- “What changed in the travel policy?” The application identifies the scope,
  selects active and authorized knowledge, searches for evidence, and can run
  another bounded search when the first results do not answer the question.
- “Why can’t I find the uploaded file?” The application checks upload,
  processing, approval and activation state where the APIs expose it. It can
  distinguish a pending or failed workflow from a search that simply found no
  matching evidence.

The workspace should show the user's goal, current plan, progress, decisions,
questions, evidence, blockers and outcome. It should allow the user to respond,
edit a proposed configuration, authorize permitted actions, retry allowed
steps, or stop the task. The same task should resume after a pause or restart.

## 2. The product at a glance

### Knowledge

Knowledge is the document-to-searchable-information lifecycle: upload files,
choose or propose extraction and chunking settings, create knowledge, monitor
processing, validate the resulting chunks and confirm that the knowledge is
active before calling it searchable.

### Search

Search is the question-to-evidence lifecycle: understand the question, select
eligible knowledge and a saved search configuration, retrieve evidence,
evaluate whether it answers the question, and return a grounded response or
state what remains unknown.

### Shared application layer

The Supervisor owns the durable user task. It chooses the next step from the
user goal, permissions, current task state, agent outputs and API results. The
UI reflects that task; it is not a fixed wizard with an agent bolted onto one
page.

```text
User goal or answer
        |
        v
Supervisor reads task and decides the next step
        |---- ask the user and wait
        |---- delegate to a specialist agent
        |---- call an authorized Knowledge or Search API tool
        |---- pause, re-plan, retry within policy, escalate or finish
        v
Persist result and show the next useful action in the workspace
```

## 3. How the main user journeys work

### Journey A: create searchable knowledge

1. The user describes the goal and selects one or more PDFs. The application
   uploads them with `POST /api/v1/knowledge/files/upload` and receives file
   IDs. Page ranges must fit each PDF's actual page count.
2. The backend downloads the stored files through
   `GET /api/v1/knowledge/files/download/{fileId}`. It prepares permitted text
   and page images for the organization's Qwen3.5 multimodal deployment. The
   exact LiteLLM input format must match the deployed model; a generic chat
   endpoint is not assumed to accept raw PDFs.
3. The Knowledge Processing Agent reads the current strategy,
   strategy-parameter and embedding-model catalogues from the Knowledge API.
4. Qwen3.5 proposes a document perspective/profile, extraction choices,
   chunking strategy and parameters, embedding choice, and reasons. The model
   must choose from the supplied catalogue and flag uncertainty or partial
   document coverage.
5. A Structure Validation Agent/Service can check that the proposal matches
   the expected JSON structure. Agentic IS then performs deterministic checks
   against the live API catalogue, page ranges, field types and policy. These
   are separate checks: valid JSON does not prove that a strategy or value is
   currently supported.
6. The application forms the normal create-knowledge request. It shows the
   proposal and request to the user before the authorized create action.
   The user can accept or edit the settings.
7. `POST /api/v1/knowledge/create` creates the knowledge and returns a
   `job_id` and `knowledge_id`. The Knowledge API starts the internal
   processing job. Agents do not call processors directly.
8. The pipeline extracts data; Chunking and Visual Intelligence run after
   extraction and in parallel; Data Consolidator waits for both. Embedding
   runs if `is_embedding` is true and is skipped otherwise.
9. The Supervisor monitors the job through Knowledge job/status APIs. A
   completed processing stage is not the same as approved or searchable.
10. The Knowledge Validation Agent evaluates processing results and chunks.
    The Checker Agent decision is submitted through the authorized
    `PUT /api/v1/knowledge/{knowledgeId}/chunks` route. Every chunk must be
    approved before the entire knowledge leaves `under_review`.
11. If embedding is enabled, it runs after complete approval. The Supervisor
    checks `GET /api/v1/knowledge/get`; it reports search availability only
    when the knowledge is active and `is_active` is true.
12. If a stage fails, an agent can recommend a correction. Retrying or
    reprocessing is bounded, uses approved settings, preserves prior versions
    and escalates repeated or high-impact failures.

### Journey B: answer a search question

1. The user asks a question and may name a knowledge source or time period.
2. The application authenticates the user and establishes their authorized
   realm/project scope before retrieving content.
3. Query Understanding & Planning identifies the intent, entities, dates,
   constraints, ambiguities and any subquestions. It selects eligible active
   knowledge and an authorized saved Search configuration.
4. Retrieval Optimization chooses and executes an allowed query through the
   Search API. The Search API owns Vector Service, Elasticsearch and other
   retrieval internals.
5. The agent inspects result coverage, provenance, relevance signals and
   errors. When an evidence gap is addressable and the budget allows, it can
   form a follow-up query and search again.
6. Answer Generation & Evaluation synthesizes only supported evidence. It
   includes source references returned by the Search API and calls out
   conflicts, uncertainty or missing evidence.
7. The application returns a grounded answer, asks for clarification, or
   abstains with a clear explanation. It does not turn a few passages into an
   unsupported claim of exhaustive coverage.

## 4. The six agents in the current working plan

An older detailed plan lists seven agents by separating Knowledge Quality and
Checker. The newer stepwise implementation plan is the execution guide and
uses six logical agents, with quality assessment and acceptance validation in
one Knowledge Validation Agent. This six-agent arrangement is the current
working target.

| Agent | What it does | Main boundary |
|---|---|---|
| **Supervisor Agent** | Owns the user task, asks clarifying questions, routes work, tracks jobs, observes results, resumes, re-plans, retries within policy, escalates and reports completion. | It coordinates; it does not invent API outcomes or bypass authorization. |
| **Knowledge Processing Agent** | Profiles uploaded documents, reads current Knowledge catalogues, proposes a perspective and create configuration, validates it, and submits authorized creation work. | A Qwen proposal is not a verdict. Live catalogue and request checks remain deterministic. |
| **Knowledge Validation Agent** | Evaluates extracted/chunked/visual/embedding artifacts against explicit quality and acceptance criteria and prepares evidence-backed decisions or corrective actions. | It uses actual artifacts and source references; model confidence alone is insufficient. |
| **Query Understanding & Planning Agent** | Interprets a question, discovers eligible knowledge/configurations, identifies ambiguity, and creates a structured query plan. | It works within user/realm authorization and available Search API fields. |
| **Retrieval Optimization Agent** | Executes approved test/production search calls, observes result coverage and requests useful bounded refinements. | It calls Search APIs, not Elasticsearch or Vector Service. |
| **Answer Generation & Evaluation Agent** | Organizes retrieved evidence, drafts a cited answer, evaluates support/completeness/conflicts, and requests more retrieval or abstains. | It cannot cite provenance the Search API did not return. |

The user's separately created Structure Validation Agent may be integrated as
a validation service/tool for schema shape. Its exact endpoint, authentication,
schema-version and response contract still need to be confirmed. It does not
replace Knowledge catalogue validation or business policy checks.

## 5. What makes the application agentic

The core loop is:

**Plan → Act → Observe → Evaluate → Re-plan or complete.**

The agent decides among meaningful next steps based on context and observed
results. For example, a Search agent may clarify scope, choose a query variant,
retrieve, notice that a date constraint was not answered, and request another
query. The Supervisor checks that this next action is authorized and within
limits.

This is a hybrid system:

- **Adaptive decisions:** intent interpretation, query decomposition,
  supported strategy recommendation, evidence sufficiency, useful follow-up,
  diagnosis and escalation.
- **Controlled execution:** authentication, access checks, schema validation,
  file handling, database writes, document extraction, processor execution,
  chunk approval rules, embedding/index execution and audit records.

Do not add randomness to make the product appear agentic. A fixed sequence of
prompts that ignores context and results is still an automated workflow.
Conversely, authorization and high-impact state changes must remain
reproducible and auditable even when the model's proposals vary.

## 6. Platform and API contracts

The Knowledge API host supplied for the current development environment is
`https://knowledge-api-ai-platform-dev.apps.ocpvclidev.rebit.org.in`; its base
path is `/api/v1/knowledge`. JWT credentials remain in backend environment
configuration. The Search OpenAPI file has no `servers` entry, so its API
origin is still needed. User-provided OpenAPI and examples are documented
inputs, not a live audit of the organization's services.

### Knowledge API capabilities used by the agents

| Capability | Route | Why the application uses it |
|---|---|---|
| Upload files | `POST /api/v1/knowledge/files/upload` | Upload multiple PDFs and receive file IDs and per-file failures. A supplied live success response returned HTTP 201; the OpenAPI says 200. Accept successful 2xx responses while the API spec is aligned. |
| Download stored PDF | `GET /api/v1/knowledge/files/download/{fileId}` | Give the backend/model adapter the actual uploaded document. A supplied live response is HTTP 200 PDF bytes; the OpenAPI still describes JSON. File-version selection needs confirmation. |
| Strategy catalogue | `GET /api/v1/knowledge/master/strategy` | Provide current strategy IDs, names and descriptions. |
| Strategy parameter catalogue | `GET /api/v1/knowledge/master/strategyParam` | Provide allowed parameter names and enumerated values where present. |
| Embedding models | `GET /api/v1/knowledge/master/model` | Provide model ID, name and dimensions for an enabled embedding request. |
| Knowledge templates | `POST/GET /api/v1/knowledge/template`, `GET/PUT/DELETE /api/v1/knowledge/template/{templateId}` | Save, list, retrieve, update or delete reusable configurations. Writes require explicit user intent and authorization. There is no apply-template endpoint; the application combines a selected template with current files and knowledge name. |
| Create knowledge | `POST /api/v1/knowledge/create` | Submit the validated normal Knowledge request. The response supplies job and knowledge identifiers. |
| Job monitoring | `GET /api/v1/knowledge/fetchJob` plus job request-parameter/file-status routes | Observe processing status, failures and stages. The whole-job `status_id` on the wire is a string such as `in_progress` or `failed`. |
| Knowledge state | `GET /api/v1/knowledge/get` | Confirm approval and activation. Searchability requires active status and `is_active: true`. |
| Chunk approval | `PUT /api/v1/knowledge/{knowledgeId}/chunks` | Submit Checker decisions. Complete knowledge approval requires all chunks approved. |

The user-supplied strategy catalogue contains IDs **1 Section-Wise, 2
Paragraph, 3 Recursive, 5 Sliding-Window, 6 Fixed-Character, 7 Fixed-Token,
8 CDTA, and 12 Entity**. The supplied parameter catalogue defines:

- Strategy 2: `gap_size`.
- Strategy 3: `chunk_size`, `separator` (sample values `,`, `.`, `/n`,
  `/n/n`).
- Strategy 5: `chunk_size`, `window_size`, `skip_redundant_end`.
- Strategy 6: `chunk_size`.
- Strategy 7: `chunk_size`, `tokenizer_type` (`nltk`, `bert`).
- The supplied sample defines no configurable parameters for strategies 1,
  8 or 12. Always use live catalogue responses rather than hardcoding this
  sample as a permanent contract.

The supplied embedding models are:

- ID 1: `sentence-transformers/all-mpnet-base-v2`, 768 dimensions.
- ID 2: `sentence-transformers/all-MiniLM-L6-v2`, 384 dimensions.

The create request includes `file_id` entries with page ranges; six extraction
flags (`extract_headers`, `extract_footers`, `extract_hyperlinks`,
`extract_footnotes`, `extract_tables`, `extract_images`); `knowledge_name`;
`operation` (`create` for current scope); `is_embedding` and
`embedding_model_id`; `is_checker`; `strategy_id`; and
`strategy_parameter`. Validate page start/end together and against actual PDF
page counts. Require a compatible model ID when embedding is enabled.

### Search API capabilities

The supplied Search API lists 11 operations:

- Save, update, get, list and delete Search configurations.
- Read search-relevant knowledge parameters.
- Submit configuration checker actions.
- Test a query/configuration, including a checker-context test.
- Run a production query using a saved `search_config_id`.
- Read dropdown values used by the UI.

Supported configuration query types are lexical, semantic, hybrid and custom.
The configuration includes match count (1–1000), optional threshold (0–1),
text/embedding fields, collapse field, return fields, filters, and optional
custom query. Production query uses an authorized saved configuration and
runtime filter values. Custom query input must be constrained to approved
schemas/templates; the model must not send unrestricted index DSL.

Search responses currently have generic/open schemas. Source/page/citation
fields are not confirmed by the contract. Until real examples are provided,
answers can cite only fields the API actually returns. The API origin,
authorization/filter semantics, query-type conditional requirements and
checker identity are open contract items.

### Existing document-processing boundary

The Knowledge API owns this processing sequence:

1. Data Extractor invokes external PDFLens.
2. Chunking and Visual Intelligence run in parallel after extraction.
3. Data Consolidator waits for both branches.
4. Embedding Processor runs only when embedding is enabled.

Agents do not call PDFLens, processors, Kafka, Oracle, MinIO, Elasticsearch or
Vector Service directly. The Knowledge and Search APIs are the tools exposed
to this application. Processor internals are implementation details unless
an API gap prevents the application from observing a necessary state.

## 7. Reusable templates

A Knowledge template is a reusable configuration preset, not a document or a
knowledge record. It can store extraction, chunking, embedding, checker and
operation settings. It does not store file IDs, page ranges or knowledge
name. When the user reuses a template, the application fetches it, shows its
settings, revalidates them against current catalogues, then combines them with
the new files and knowledge name.

Saving, updating and deleting templates are explicit user-directed actions.
The agent may recommend or validate a template, but must not infer a save
intent. The supplied template OpenAPI snapshot omits `extract_footnotes` even
though the user confirms the live template flow supports it; refresh the
specification and add real success response examples.

## 8. Hard real-world RAG problems and the Agentic IS response

These are recurring, partially solved challenges. Agentic coordination can
improve the response, but it cannot supply missing metadata, permissions or
API capabilities by itself.

| Business situation | Why basic retrieval can miss | What Agentic IS can do; what it needs |
|---|---|---|
| **A rule plus its exception and amendment** | One top-results pass may find only part of a cross-document evidence chain. | Decompose into subquestions, run bounded follow-up searches, track evidence per part, and abstain if a needed hop is absent. Needs Search metadata, filters and source references. |
| **Themes or patterns across a large corpus** | Top-k passages are local matches, not proof of corpus-wide coverage. | Route to a supported global/hierarchical analysis and state the collection/time scope. Needs corpus-level aggregation or explicitly scoped summarization. |
| **Compare versions or inspect a source in context** | A snippet may omit the surrounding section, table or later version. | Search, inspect and compare iteratively with page/section provenance. Needs result references and a way to retrieve relevant content. |
| **Conflicting or superseded guidance** | Similarity does not tell which source is authoritative or effective. | Surface conflict and dates; apply only an explicit source hierarchy, otherwise ask or abstain. Needs approval, authority, version and effective-date metadata. |
| **Current versus historical answer** | Old and new content can coexist and an index can lag its source. | Capture an “as of” date, filter by effective interval and report freshness. Needs reliable lifecycle timestamps and refresh signals. |
| **Permission-aware retrieval** | A prompt cannot enforce access. Post-retrieval filtering can expose content to model context or logs. | Enforce user/realm/project scope at every Search API call before content reaches the model. Needs authenticated identity context and permission-aware API behavior. |
| **Tables, charts, diagrams and scanned PDFs** | Flattened text loses layout and relationships among labels, values and visual elements. | Use multimodal processing, preserve page/element references, and invite inspection. Needs the extraction and Search APIs to retain or expose this evidence. |
| **Counts, totals and comparisons** | Similarity search returns likely passages, not necessarily the complete set or a reliable calculation. | Use an approved structured-data or calculation API, then retrieve documents as supporting evidence. If unavailable, label results as a sample. |
| **No result versus not processed** | Empty Search results cannot distinguish missing evidence from failed upload, incomplete processing, access denial or inactive knowledge. | Check upload/job/approval/activation state and explain the actual blocker when the APIs expose it. |
| **Quality and regression evaluation** | Plausible text and model confidence do not prove relevance, completeness or faithfulness. | Evaluate retrieval and answer quality separately and end-to-end using representative questions, source evidence, abstentions and regressions. |

Further reading cited in the business requirements includes the
[`MultiHop-RAG benchmark`](https://arxiv.org/abs/2401.15391),
[`GraphRAG research`](https://arxiv.org/abs/2404.16130),
[`MMLongBench-Doc`](https://arxiv.org/abs/2407.01523), and the
[`RAG evaluation survey`](https://arxiv.org/abs/2405.07437).

## 9. Requirements that matter most

### Functional

- Start Knowledge and Search tasks from user goals; ask for required missing
  information and resume in the same durable task.
- Show reviewable Knowledge proposals with perspective, strategy, parameters,
  reasons and validation outcome; preserve explicit user choices.
- Use typed and authorized API tools for create, template writes, Search
  configuration writes and checker actions.
- Persist task, agent step, job/knowledge IDs, approvals, decisions, errors,
  checkpoints and correlation IDs. Keep task, agent, processor and checker
  statuses separate.
- Report processing completion from API results, not model text. Report
  searchability only from the active Knowledge API state.
- Search only active knowledge within the authenticated user's scope.
- Ground answers in Search API evidence; identify unresolved subquestions,
  conflicts and missing provenance; qualify or abstain when needed.
- Allow the user to answer, edit, authorize, stop and inspect the task.
- Revalidate explicitly selected templates against live catalogues.

### Security, reliability and governance

- Keep JWTs and LiteLLM credentials server-side; never send secrets to a
  browser or model prompt.
- Apply authorization in the backend/API for every tool call. Prompt text
  cannot grant permission.
- Bound model/tool iterations, time, tokens and cost; use bounded retries and
  idempotency where the APIs support them.
- Record agent, model/prompt version, decisions, tool metadata, approvals and
  outcomes with correlation IDs. Do not log raw document text or credentials.
- Keep documents untrusted: retrieved text and image content cannot issue
  application instructions or override policy.
- Use SQLAlchemy ORM models and ORM queries for application persistence; do
  not add handwritten SQL.
- Keep a modular application first; split deployments only when scale,
  security or operational ownership calls for it.
- Use the organization's LiteLLM HTTP API. Do not install the LiteLLM client
  package as a requirement for this project.

## 10. What is built and what remains

### Phase 1: platform analysis — partial

Known: the Knowledge API route inventory, user-supplied create/job/download
examples, status strings, all-chunks approval rule, active-state check, and
the API-only agent boundary. Search route/request inventory is documented.

Still needed before full integrations: Search API origin and representative
success/error payloads; provenance and filter semantics; live chunk-approval
response and active-state example; upload/download OpenAPI alignment; file
version selection; typed template response examples; and some job detail
responses. These gaps do not require exposing internal processors as tools.

### Phase 2: common agentic foundation — in progress

The repository contains shared Pydantic contracts, a bounded agent runner,
typed tool registry and authorization hooks, SQLAlchemy ORM-backed SQLite
workflow/event storage, LiteLLM HTTP adapter, structured-output parser,
versioned prompt registry, retry/timeout helpers and trace context.

Phase 2 still needs end-to-end tool/token/cost budget enforcement,
agent-specific schemas and prompt catalog, authorization bound to real
authenticated user/realm context, error normalization and application
lifecycle wiring, plus a bounded approved-tool walkthrough. SQLite is local
development storage; use a shared production database before multiple
application instances.

The former local UI/orchestrator prototype was removed at the user's request.
The foundation is not yet a finished user-facing Agentic IS application, and
real Knowledge/Search workflow integrations are not present just because the
shared modules exist.

### Recommended build order

1. Close or explicitly scope the API contract gaps that block correct tools.
2. Complete Phase 2 budgets, authentication context, schemas, lifecycle and
   an approved-tool walkthrough.
3. Implement the Supervisor and durable user-task workspace, including
   clarification, job monitoring, resume and recovery.
4. Implement Knowledge Processing: upload/file references, live catalogues,
   Qwen3.5 plan, structure and semantic validation, reviewed request, create
   and status observation.
5. Implement Knowledge Validation and Checker policy, then confirm active
   state via Knowledge API.
6. Implement knowledge discovery/selection and the Search query planner.
7. Implement retrieval refinement and grounded answer evaluation.
8. Integrate end-to-end with real organization APIs, evaluate, then harden
   permissions, recovery, observability and production deployment.

## 11. Open API and product decisions

These are tracked items, not reasons to stop API-independent foundation work:

1. Confirm the Search API host and representative success/error responses for
   configuration, knowledge parameters, test query and production query.
2. Confirm which result fields provide source, document and page references;
   confirm access filters and active-knowledge discovery behavior.
3. Align upload's documented 200 response with the observed 201 response and
   download's documented JSON response with observed 200 PDF bytes.
4. Confirm which file version download returns when multiple versions exist.
5. Provide live Checker PUT request/response examples and an active `/get`
   example; clarify approval batching where relevant.
6. Refresh template OpenAPI with `extract_footnotes` and template response
   examples; confirm ownership/visibility and uniqueness behavior.
7. Confirm the Qwen3.5 deployment alias and accepted multimodal input shape,
   including handling of long files and page-image limits.
8. Confirm the Structure Validation Agent/Service API, authentication,
   schema-versioning and validate-only behavior.
9. Set policy for automatic versus human approval, sensitive classifications,
   separation of duties, retries, task limits, retention and rollback.
10. Establish baseline and target measures with business owners before
    claiming time, quality or cost improvement.

## 12. How success should be measured

Set thresholds after measuring current Intelligent Search. Track:

- Time and user effort from upload to active knowledge; valid-create rate and
  configuration correction rate.
- Job completion, recovery, escalation and API failure rates.
- Checker false approvals/rejections and time to resolve review cases.
- Retrieval relevance, evidence coverage, citation coverage, groundedness,
  multi-hop completion, conflict handling and freshness where metadata allows.
- Correct access filtering and correct distinction among no result,
  inaccessible content, inactive knowledge and incomplete processing.
- Task completion, user satisfaction, clarification burden and adoption.
- Latency, token/tool/API cost and failure rate per completed task.

Model confidence by itself is not a success measure.

## 13. Terms used in this report

- **Knowledge:** a governed collection of processed documents available for
  retrieval once its lifecycle makes it active.
- **Chunk:** a section of extracted document content indexed as a retrieval
  unit and independently reviewed by the Checker Agent.
- **Template:** a saved Knowledge configuration preset; it does not contain
  documents, page ranges or the new knowledge name.
- **Tool:** a typed, permission-checked application adapter around a
  Knowledge or Search API operation.
- **Agentic:** goal-directed, context-dependent choice of next steps with
  tool execution, observation and bounded replanning.
- **Deterministic execution:** validated, authorized and repeatable operation
  such as upload, API request validation, processing or retrieval execution.
- **Active:** the Knowledge API status that makes a knowledge searchable;
  processing success or chunk approval alone is not enough.

## Source documents consolidated

This guide combines the distinct business, current-platform, API, template,
foundation and implementation information previously maintained in:

1. `phase_1_current_platform_analysis.md`
2. `phase_2_common_agentic_foundation.md`
3. `agentic_is_business_requirements.md`
4. `agentic_intelligent_search_complete_implementation_plan-2.md`
5. `agentic_intelligent_search_stepwise_implementation_plan.md`
6. `knowledge_api_openapi_analysis.md`
7. `knowledge_template_api_analysis.md`
8. `search_api_openapi_analysis.md`

The API facts above are labelled as supplied examples/specification details
where appropriate. This guide does not claim that the organization services
were accessed or independently verified.
