# Agentic Intelligent Search (Agentic IS)
## Step-wise Sequential Implementation Plan

**Document type:** Technical implementation plan  
**Architecture:** Two business modules, six logical agents, existing processing and retrieval infrastructure  
**Status:** Phase 1 discovery is partial; Phase 2 common foundation is in progress.

For a consolidated, plain-language overview of the business journeys,
architecture, API boundaries and open decisions, see the
[Agentic IS human-centred guide](agentic_intelligent_search_reader_guide.md).

### Repository execution tracker

This tracked copy is the working implementation guide. The original supplied
file remains in Downloads. On 9 December 2026, the repository and user-supplied
API details were inventoried in
[`phase_1_current_platform_analysis.md`](phase_1_current_platform_analysis.md).

- Phase 1.1 Knowledge API analysis: **partial; clarified**; user examples now
  confirm create/fetch-job responses, string job status, PDF download bytes,
  Checker Agent approval via PUT chunks, and `/get` fields for active status.
  Remaining response schemas, approval transition details, and download
  version selection are tracked in the
  [Knowledge API analysis](knowledge_api_openapi_analysis.md) and
  [template API analysis](knowledge_template_api_analysis.md).
- Phase 1.2 Search API analysis: **partial**; the supplied OpenAPI documents
  11 routes and request contracts. API origin, typed response examples,
  authorization/filter semantics, and result/provenance fields remain open.
  See the [Search API analysis](search_api_openapi_analysis.md).
- Phase 1.3 API-owned processing boundary: **partial**; create returns job and
  knowledge IDs, fetchJob exposes stage progress, Checker Agent approves via
  PUT chunks, and `/api/v1/knowledge/get` exposes active status. The rule that
  every chunk must be approved before knowledge leaves `under_review` is
  confirmed; live approval and active-state examples remain pending.
  Kafka/event contracts are **deferred**, not agent tools or a Phase 1 gate.
- Phase 1.4 infrastructure boundary: **sufficient for the current agent
  scope**; internal DDL/storage/broker details are not required unless they
  affect externally visible API behavior.
- Phase 1 exit criterion: **not met**. Continue with API-independent Phase 2
  foundation work; defer Knowledge/Search integrations until their open
  response details are supplied.

- Phase 2 common foundation: **in progress**; shared Pydantic contracts,
  agent runner, SQLAlchemy ORM-backed SQLite workflow/event store, tool
  registry and authorization hooks, LiteLLM HTTP client, prompt registry,
  structured-output parser, retry/timeout helpers, and trace context are
  implemented. End-to-end budget
  enforcement, authenticated authorization wiring, app lifecycle, and a
  bounded-tool execution walkthrough remain. See
  [Phase 2 foundation](phase_2_common_agentic_foundation.md).

The local Orchestrator/UI prototype was removed at the user's request on
9 December 2026. Phase 2 common foundation code is now being added under
`intelligent_search/core`; no production Knowledge/Search agent tools or
workflow integrations are present yet.

## 1. Purpose and target architecture

This document defines a sequential approach for evolving the existing Intelligent Search platform into Agentic Intelligent Search. Preserve the two existing business modules:

1. **Knowledge Module:** knowledge creation, document processing, quality validation and authorized publication.
2. **Search Module:** knowledge discovery and selection, query understanding, retrieval optimization and grounded answer generation.

A shared **Supervisor Agent** coordinates both modules.

### Six logical agents

| # | Agent | Module | Responsibility |
|---:|---|---|---|
| 1 | Supervisor Agent | Shared | Request routing, agent coordination, workflow state, job monitoring and failure handling |
| 2 | Knowledge Processing Agent | Knowledge | Knowledge creation and processing orchestration |
| 3 | Knowledge Validation Agent | Knowledge | Quality assessment and acceptance validation |
| 4 | Query Understanding & Planning Agent | Search | Query analysis, knowledge discovery/selection and search planning |
| 5 | Retrieval Optimization Agent | Search | Retrieval strategy, execution coordination and result refinement |
| 6 | Answer Generation & Evaluation Agent | Search | Evidence-grounded answer generation and evaluation |

**Architecture boundary:** Agents are the reasoning and decision-making layer. The only agent tools are application-facing Knowledge and Search APIs. The Knowledge API owns Knowledge job creation and dispatches the existing five Kafka processors internally; agents do not call processor, Kafka, Oracle, MinIO, Elasticsearch, or Vector Service interfaces directly.

**Application-level agentic behavior:** The user-facing application is
goal-driven, not a fixed sequence of pages that merely invokes an agent at one
step. The Supervisor is the application runtime's decision-maker: it interprets
the user's objective, asks for missing information, selects and orders agents
and API tools based on current state, observes results, and chooses whether to
continue, re-plan, pause for approval, or finish. The UI presents that living
plan and lets the user answer, review, approve, correct, or stop it. Forms,
permissions, API execution and persistence remain explicit and controlled.

## 2. Existing components to reuse

### Knowledge side
- Knowledge API and resource/file management APIs.
- Existing `fetch_job` API.
- Job Tracker and processor status records.
- Five Kafka processors.
- External PDFLens document extraction service.
- MinIO document/object storage and Oracle DB.
- Existing chunking and embedding services.

### Search side
- Search configuration APIs.
- Knowledge parameters and index mapping API.
- Vector Service and Elasticsearch.
- BM25 lexical retrieval, KNN semantic retrieval and RRF hybrid retrieval.
- Existing Custom Query capability.
- Existing result metadata and source references.

### Confirmed five-processor sequence

1. Data Extractor runs and invokes external PDFLens.
2. After extraction, Chunking Processor and Visual Intelligence Processor run in parallel.
3. Data Consolidator runs only after both parallel branches complete successfully.
4. The system evaluates `is_embedding`:
   - `true`: Embedding Processor runs.
   - `false`: Embedding Processor is skipped.

The five processors are **Data Extractor, Chunking Processor, Visual Intelligence Processor, Data Consolidator and Embedding Processor**. PDFLens is an external extraction service, not a Kafka processor.

---

# 3. Sequential implementation phases

## Phase 1 – Analyse the existing Intelligent Search platform

**Objective:** Establish accurate application-facing Knowledge and Search API contracts and externally visible workflow behavior before adding agent logic. Internal processor details are background context, not agent tool contracts.

### Step 1.1 – Analyse Knowledge Module APIs
Document:
- Knowledge creation API and request schema.
- Resource/file upload and management APIs.
- Knowledge parameters API.
- `fetch_job` request and response schema.
- Overall job status and individual processor statuses, if returned.
- Job ID and knowledge ID relationship.
- Chunking strategies and supported parameters.
- Embedding configuration and model identifiers.
- Knowledge publication/searchability contract.
- Existing maker-checker or human approval behaviour, if present.

### Step 1.2 – Analyse Search Module APIs
Document:
- Search configuration create/update/read APIs.
- Knowledge ID to index name mapping.
- Knowledge metadata API response.
- Search execution API.
- Search API request and response contracts, including supported retrieval
  methods and parameters.
- BM25, KNN and RRF parameters.
- Custom Query contract.
- Return fields, match count, thresholds and filters.
- Document IDs, chunk IDs, page numbers and source metadata in results.

### Step 1.3 – Record the API-owned processing boundary

Confirm from the Knowledge API contract/behavior that `POST /api/v1/knowledge/create`
starts the existing processing flow and that job APIs expose the status needed
by the application. Do not build agent tools for individual processors.
Detailed Kafka topics, event schemas, consumer groups, retries and dead-letter
behavior are deferred unless the application APIs fail to expose a status or
recovery capability required by the workflow.

### Step 1.4 – Record infrastructure boundaries

Document only enough context to understand that the Knowledge and Search APIs
encapsulate Oracle, MinIO, Kafka, Elasticsearch, PDFLens, Vector Service and
embedding execution. Their internal interfaces are outside the agent tool
boundary; inspect them only if a required capability is absent from the APIs.

**Deliverables:** Current-state API-level architecture, Knowledge/Search API inventory and OpenAPI, externally visible create/job/search flows, status/error contract and unresolved-assumption list. Internal processor and database maps are optional operational references.

**Exit criterion:** The team can explain the agent-facing Knowledge and Search flows, supported tools, request/response contracts, and API-owned processing/job lifecycle from verified contracts rather than assumptions.

## Phase 2 – Build the common agentic foundation

**Execution tracker:** Started. Shared request/response schemas, agent
protocol/runner, SQLite workflow state, typed tool registry, authorization
hooks, LiteLLM HTTP client, prompt registry, retry/timeout helpers, and trace
context are present. See
[`phase_2_common_agentic_foundation.md`](phase_2_common_agentic_foundation.md)
for implemented scope and remaining exit criteria. Phase 2 is not complete.

**Objective:** Establish consistent interfaces, state, security and observability for all agents.

For the business case, product use cases and measurable requirements, see the
[Agentic IS business requirements](agentic_is_business_requirements.md).

### Step 2.1 – Define standard agent request and response

Illustrative request:

```json
{
  "task_id": "TASK_001",
  "conversation_id": "CONV_001",
  "agent_name": "knowledge_processing_agent",
  "input": {},
  "context": {},
  "metadata": {}
}
```

Illustrative response:

```json
{
  "task_id": "TASK_001",
  "agent_name": "knowledge_processing_agent",
  "status": "SUCCESS",
  "output": {},
  "next_action": null,
  "error": null
}
```

Use Pydantic schemas, explicit status enums and schema versions.

### Step 2.2 – Implement shared components
- LLM client/model gateway adapter.
- Agent base class or common agent protocol.
- Prompt manager and prompt versioning.
- Tool registry with allow-listed tools.
- Structured output parser and schema validation.
- Agent state and context managers.
- Retry and timeout policies.
- Audit logging and distributed tracing.
- Token and model-cost tracking.
- Human-intervention interface.

### Step 2.3 – Define persistent workflow state

Persist at least:
- Task ID, conversation ID and user/tenant identifiers as applicable.
- Current module, workflow type, current agent and workflow step.
- Knowledge ID and job ID, where applicable.
- Selected knowledge IDs and index references, where applicable.
- User-selected configuration.
- Agent execution history and workflow status.
- Retry count, last error and validation decision.
- Timestamps, correlation ID and trace ID.

Use durable storage. Do not rely only on in-memory state or LLM conversation history.

### Step 2.4 – Define tool permissions
Give each agent only the tools it needs. Enforce authorization in APIs and services, not just in prompts.

**Deliverables:** Common schemas, agent framework, tool registry, persistent workflow-state model, prompt/model configuration and security/observability conventions.

**Exit criterion:** A test agent can invoke an approved tool, return schema-valid output and persist execution state.

## Phase 3 – Implement the Supervisor Agent

**Objective:** Build the application-level agentic runtime and central
coordinator for both modules. A request enters as a user goal and remains one
resumable application task while the Supervisor decides what should happen
next.

### Step 3.1 – Interpret user goals and resolve missing information
Accept an objective plus user scope, attachments/selections and conversation
references. Classify likely work into supported workflow types:
- Knowledge creation or management.
- Knowledge job status inquiry.
- Search request.
- Search configuration operation.
- Unsupported or ambiguous request.

Use explicit rules for clear commands and semantic interpretation where the
intent needs reasoning. Ask only for required information that is still
missing; keep the task open while awaiting the user's answer.

### Step 3.2 – Build and adapt the task plan
Create a short plan from the goal, policy, available agents/tools and current
workflow state. The Supervisor may change the next step after an agent or API
result. Enforce configured step, tool, time, token and cost limits.

### Step 3.3 – Route to agents and tools

| Request/workflow | Initial delegation |
|---|---|
| Create knowledge | Knowledge Processing Agent |
| Validate completed knowledge | Knowledge Validation Agent |
| Search a question | Query Understanding & Planning Agent |
| Refine retrieval | Retrieval Optimization Agent |
| Generate/evaluate answer | Answer Generation & Evaluation Agent |

### Step 3.4 – Coordinate the application session
The Supervisor:
- Creates and updates workflow state.
- Invokes agents and passes validated outputs.
- Enforces workflow transitions.
- Handles timeouts and failures.
- Applies bounded retry policies.
- Escalates to a human when required.
- Maintains an auditable execution history.
- Streams meaningful progress, questions and decisions to the UI.
- Accepts user answers, corrections, approvals and stop requests as new
  events in the same task.
- Pauses when a decision or authorization is required, then resumes from
  durable state.

### Step 3.5 – Integrate the existing `fetch_job` API
1. Receive the `job_id` from knowledge creation.
2. Persist the `job_id` in workflow state.
3. Call `fetch_job` using its actual API contract.
4. Read overall job status and processor-level statuses, if provided.
5. If still in progress, schedule a later check.
6. If failed, inspect available error details and apply the configured failure policy.
7. If all required stages have succeeded, invoke Knowledge Validation Agent.

Use bounded polling, configurable intervals, backoff, maximum elapsed time and cancellation handling. Avoid a tight polling loop. If the API returns only an overall status, do not assume processor-level fields exist.

### Step 3.6 – Implement recovery
On service restart, resume from persisted workflow state and reconcile the job through `fetch_job` before continuing.

**Deliverables:** Supervisor as the application-level agentic runtime, user-goal
intake and clarification, adaptive planning/routing, a task event/progress
contract for the UI, workflow transitions, `fetch_job` integration,
timeout/retry/escalation and recovery behaviour.

**Exit criterion:** A user can give a goal, answer a follow-up, review/approve
an action, see progress, and resume or stop the task; the Supervisor makes
context-dependent next-step decisions and persists them while monitoring an
existing Knowledge job.

## Phase 4 – Implement the Knowledge Processing Agent

**Objective:** Validate and submit the knowledge request through the Knowledge API, then hand the returned job reference to the Supervisor. The Knowledge API owns pipeline execution.

### Step 4.1 – Define knowledge creation input
Use the existing API schema for:
- Uploaded document/file identifiers.
- Knowledge name and description.
- Extraction options.
- Chunking strategy and strategy-specific parameters.
- Embedding flag (`is_embedding`).
- Embedding model ID, when required.
- Page ranges or other supported controls.

### Step 4.2 – Validate the request
Check required fields, file references/formats, chunking parameter compatibility, embedding configuration, authorization and business constraints. Do not silently override explicit user choices. Ask for clarification or return a validation error when required.

### Step 4.3 – Determine the processing plan
Prepare a structured plan using supported capabilities. The agent may recommend a strategy, but existing services enforce valid execution parameters.

### Step 4.4 – Invoke Knowledge API
Call the existing Knowledge API to create knowledge. That API initiates the
job and advances the internal processor pipeline; the agent does not invoke
processors directly.

### Step 4.5 – Capture identifiers and configuration
Persist `knowledge_id`, `job_id`, document identifiers, extraction/chunking/embedding configuration and correlation IDs.

### Step 4.6 – Hand off monitoring
Return job information to Supervisor. Supervisor uses `fetch_job`; the Knowledge Processing Agent must not run an unbounded polling loop.

### Step 4.7 – Handle exceptions
Supervisor may delegate failure diagnosis or permitted corrective action to this agent. Reprocessing must respect idempotency and the existing job contract.

**Deliverables:** Knowledge Processing Agent, Knowledge API tool, request validation, processing-plan schema and job handoff.

**Exit criterion:** A valid request creates knowledge through the existing pipeline and returns a durable job reference.

## Phase 5 – Implement the Knowledge Validation Agent

**Objective:** Merge Knowledge Quality and Checker responsibilities into one agent while preserving separate internal assessment and acceptance stages.

### Step 5.1 – Define validation inputs
Use available processing artifacts and metadata:
- Knowledge ID and job ID.
- Expected and processed document identifiers.
- Extraction outputs.
- Chunk metadata and source references.
- Visual processing outputs.
- Embedding status/coverage, when applicable.
- Processor/job status details.
- Configured acceptance criteria.

### Step 5.2 – Implement quality assessment

| Dimension | Example checks |
|---|---|
| Document coverage | Expected documents were processed |
| Extraction quality | Extracted content is usable and sufficiently complete |
| Page coverage | Expected page content is represented |
| Chunk quality | Chunks are coherent and useful for retrieval |
| Duplicate detection | Unnecessary duplicate chunks are identified |
| Metadata integrity | Document IDs, page numbers and metadata are consistent |
| Visual processing | Expected table/image artifacts are available |
| Embedding coverage | Embeddings exist when enabled and required |
| Traceability | Chunks link to source documents/pages |

Checks must reflect selected extraction options and processing mode. Embedding coverage is not a failure when embeddings were intentionally disabled.

### Step 5.3 – Implement acceptance validation
Compare assessment results with explicit, versioned acceptance criteria. Use deterministic checks wherever possible. Use LLM-based semantic assessment only where useful and record supporting evidence.

### Step 5.4 – Generate a validation report

Illustrative response:

```json
{
  "knowledge_id": "KNOW_001",
  "validation_status": "APPROVED",
  "quality_score": 92,
  "checks": {
    "document_coverage": "PASS",
    "extraction_quality": "PASS",
    "chunk_quality": "PASS",
    "metadata_integrity": "PASS",
    "embedding_coverage": "PASS"
  },
  "issues": [],
  "recommendation": "PUBLISH"
}
```

The score and thresholds are examples, not established production thresholds. Calibrate them using representative test data.

### Step 5.5 – Return a decision
- `APPROVED`
- `REJECTED`
- `HUMAN_REVIEW`

Include reasons, failed checks, evidence references and recommended next actions.

### Step 5.6 – Coordinate corrective action
Supervisor interprets the decision:
- Approved: proceed through authorized publication.
- Rejected: coordinate permitted correction/reprocessing.
- Human review: route to the designated reviewer.

The Checker Agent may submit its per-chunk decisions through `PUT /api/v1/knowledge/{knowledgeId}/chunks`, as confirmed by the user. The complete knowledge remains `under_review` until every chunk is approved. The Supervisor must verify `is_approved`, `is_active`, and `status` through `GET /api/v1/knowledge/get`; it must not treat partial approval or an approval response alone as proof the knowledge is searchable.

**Deliverables:** Validation Agent, quality-check library, versioned acceptance criteria, report schema and escalation contract.

**Exit criterion:** The agent produces reproducible validation reports and decisions on representative outputs.

## Phase 6 – Implement Knowledge Discovery and Selection

**Objective:** Enable Search to identify eligible knowledge bases relevant to a user's question. This is a capability used by the Query Understanding & Planning Agent, not a seventh agent.

### Step 6.1 – Expose or reuse metadata retrieval
Use an existing API if it supplies the required fields. Otherwise, add a focused discovery capability.

Useful metadata:
- Knowledge ID, name and description.
- Domain/category.
- Index name or search reference.
- Publication/searchability status.
- Embeddings availability.
- Supported search methods.
- Ownership/realm information, where applicable.

Illustrative metadata:

```json
{
  "knowledge_id": "KNOW_001",
  "knowledge_name": "NPA Guidelines",
  "description": "RBI guidelines related to NPA classification",
  "index_name": "npa_guidelines_index",
  "embeddings_present": true,
  "status": "published"
}
```

Actual fields must match the platform's API contract.

### Step 6.2 – Enforce eligibility and access filters
Only select knowledge that is published/searchable, accessible to the requesting user, within the correct tenant/realm/business scope and backed by a valid search mapping. Enforce authorization again during search execution.

### Step 6.3 – Implement selection modes

| Mode | Behaviour |
|---|---|
| User-selected | Search only explicitly selected knowledge, subject to access checks |
| Automatic | Agent selects eligible knowledge based on query and metadata |
| Hybrid | Respect user selection and optionally recommend additional eligible knowledge |

Define whether automatic expansion is permitted. Do not silently broaden an explicitly restricted selection.

### Step 6.4 – Return structured selection

```json
{
  "selected_knowledge": [
    {
      "knowledge_id": "KNOW_001",
      "reason": "Directly related to NPA classification"
    },
    {
      "knowledge_id": "KNOW_002",
      "reason": "Contains relevant circulars"
    }
  ]
}
```

**Deliverables:** Metadata discovery, eligibility/access filtering, selection-mode contract and structured selection response.

**Exit criterion:** Given a query and eligible metadata, the system returns valid, accessible knowledge IDs.

## Phase 7 – Implement the Query Understanding & Planning Agent

**Objective:** Convert a natural-language question into a structured search plan and select relevant knowledge.

### Step 7.1 – Analyse the question
Extract intent, main topics/subtopics, named entities/domain terms, time constraints, required facts, expected response type and explicit knowledge restrictions.

### Step 7.2 – Discover available knowledge
Invoke the Phase 6 discovery capability.

### Step 7.3 – Select relevant knowledge
Use query-to-metadata relevance, user selection, publication status, access permissions, index availability and business-scope restrictions.

### Step 7.4 – Generate subqueries
For example, for “What are the RBI guidelines for classifying a loan account as an NPA, and what are the applicable exceptions?”, possible subqueries are:
1. What is the relevant definition of an NPA?
2. What criteria apply to loan-account classification?
3. What exceptions or special cases are documented?
4. Which source circulars and amendments support the answer?

These are retrieval questions, not claims about the regulations.

### Step 7.5 – Build a structured search plan
Include original query, intent/topics, selected knowledge IDs, index references, subqueries, search configuration, filters, return fields, match count and threshold settings where supported, and available retrieval methods.

Respect saved search configurations and existing API contracts.

**Deliverables:** Query Understanding & Planning Agent, query decomposition, knowledge-selection integration and search-plan schema.

**Exit criterion:** The agent produces a valid search plan with authorized knowledge IDs and executable queries.

## Phase 8 – Implement the Retrieval Optimization Agent

**Objective:** Execute and refine retrieval through the application-facing Search API. The Search API owns calls to Vector Service and Elasticsearch.

### Step 8.1 – Receive the search plan
Consume original query, subqueries, selected knowledge IDs/index references, search configuration, filters, return fields and available retrieval capabilities.

### Step 8.2 – Select retrieval strategy

| Search type | Retrieval mechanism |
|---|---|
| Lexical | BM25 |
| Semantic | KNN |
| Hybrid | BM25 + KNN + RRF |
| Custom Query | Existing Custom Query execution contract |

Do not select semantic retrieval when the selected knowledge lacks the required embeddings or mapping.

### Step 8.3 – Invoke the Search API
Call the existing Search API using its actual request schema. The agent chooses among supported options; the Search API executes retrieval through its existing internal services.

### Step 8.4 – Process results
Where supported, consolidate results across subqueries/knowledge bases, remove redundant results, preserve source/page metadata, apply relevance rules and respect configured limits.

### Step 8.5 – Evaluate evidence sufficiency
Assess whether retrieved evidence addresses the requested parts of the question.

### Step 8.6 – Refine retrieval
If evidence is insufficient:
1. Identify missing information.
2. Refine or expand the query within policy.
3. Request another bounded retrieval iteration.
4. Compare new evidence with prior results.
5. Stop when sufficient or when iteration/time budget is exhausted.

Do not create an unbounded retrieval loop.

**Deliverables:** Retrieval Optimization Agent, Search API integration, result consolidation, provenance preservation and bounded refinement.

**Exit criterion:** The agent retrieves relevant chunks from selected knowledge and preserves source traceability.

## Phase 9 – Implement the Answer Generation & Evaluation Agent

**Objective:** Generate answers grounded in retrieved evidence and evaluate support before returning them.

### Step 9.1 – Receive retrieval evidence
Include original question, chunks, document names/IDs, knowledge IDs, page numbers, chunk IDs, source references and retrieval metadata where available.

### Step 9.2 – Organize evidence
Group by main question, subquestion, supporting facts, exceptions/qualifications and contradictory or potentially outdated information. Preserve provenance.

### Step 9.3 – Generate grounded answer
Generate from retrieved evidence. Distinguish direct evidence from inference. Do not invent facts when evidence is missing.

### Step 9.4 – Evaluate answer
Check relevance, completeness, factual support, contradictions, unsupported claims, citation correctness and source/page traceability.

### Step 9.5 – Request more retrieval when necessary
If there is a material evidence gap, return a structured retrieval request through Supervisor to Retrieval Optimization Agent. Bound the number of additional cycles.

### Step 9.6 – Return final response
Include direct answer, supporting explanation, document names, page numbers, source citations and explicit limitations where available.

**Deliverables:** Answer Generation & Evaluation Agent, grounded-answer schema, citation/provenance validation and insufficient-evidence handling.

**Exit criterion:** Factual claims in generated answers can be traced to retrieved source material.

## Phase 10 – End-to-end integration, evaluation and deployment

**Objective:** Integrate all six agents with existing services and establish production controls.

### Step 10.1 – Integrate Knowledge workflow

```text
User Request
    |
    v
Supervisor Agent
    |
    v
Knowledge Processing Agent
    |
    v
Knowledge API
    |
    v
Data Extractor
    |
    v
External PDFLens
    |
    +-------------------------------+
    |                               |
    v                               v
Chunking Processor          Visual Intelligence Processor
    |                               |
    +---------------+---------------+
                    |
                    v
            Data Consolidator
                    |
                    v
              is_embedding?
               /        \
             Yes         No
              |           |
              v           |
       Embedding Processor|
              |           |
              +-----+-----+
                    |
                    v
              Job Tracker
                    |
                    v
          Supervisor calls fetch_job
                    |
                    v
       All required stages successful?
                    |
                    v
       Knowledge Validation Agent
                    |
                    v
       Approved / Rejected / Human Review
                    |
                    v
       Authorized Knowledge Publication
```

### Step 10.2 – Integrate Search workflow

```text
User Query
    |
    v
Supervisor Agent
    |
    v
Query Understanding & Planning Agent
    |
    v
Knowledge Discovery and Selection
    |
    v
Structured Search Plan
    |
    v
Retrieval Optimization Agent
    |
    v
Existing Vector Service
    |
    v
Elasticsearch
    |
    v
Evidence Sufficiency Check
    |
    +---- Insufficient ----> Bounded Retrieval Refinement
    |
    v
Answer Generation & Evaluation Agent
    |
    v
Grounded Answer with Citations
    |
    v
Supervisor Agent
    |
    v
User
```

### Step 10.3 – Functional test scenarios

**Knowledge**
- Creation with embeddings enabled and disabled.
- All eight supported chunking strategies.
- Data Extractor, Chunking, Visual Intelligence, Data Consolidator and Embedding failures.
- Parallel branches completing in different orders.
- Consolidator dependency enforcement.
- Delayed job completion.
- `fetch_job` timeout/unavailability.
- Duplicate completion events.
- Job reconciliation after Supervisor restart.
- Validation rejection, human review and authorized publication.

**Search**
- User-selected single knowledge.
- Automatic and hybrid knowledge selection.
- Multiple knowledge bases.
- Unauthorized knowledge selection.
- Unpublished knowledge exclusion.
- Lexical, semantic, hybrid and Custom Query.
- Insufficient evidence and query refinement.
- Conflicting source documents.
- Citation and page-reference validation.
- No relevant knowledge found.

### Step 10.4 – Agent evaluation metrics

| Area | Suggested metrics |
|---|---|
| Supervisor | Routing accuracy, workflow completion, orchestration failure rate |
| Knowledge Processing | Request/configuration validity, processing initiation success |
| Knowledge Validation | Quality-issue detection precision/recall, decision consistency |
| Query Understanding | Intent accuracy, subquery coverage |
| Knowledge Selection | Selection precision/recall, unauthorized-selection rate |
| Retrieval Optimization | Recall@K, Precision@K, nDCG, evidence coverage |
| Answer Generation | Faithfulness, answer relevance, citation precision |
| Overall system | End-to-end success, latency, cost, recovery rate |

Build a representative, human-reviewed evaluation dataset before setting production thresholds.

### Step 10.5 – Production readiness
Implement:
- Authentication and authorization.
- Agent-specific tool permissions.
- Persistent workflow checkpoints.
- API timeouts and bounded retries.
- Kafka idempotency and duplicate-event handling.
- Dead-letter and failure-recovery procedures.
- Prompt and model versioning.
- Structured audit logs and distributed tracing.
- Sensitive-data handling.
- Human approval and escalation.
- Operational dashboards, alerts, rate limits and cost controls.

**Deliverables:** Integrated workflows, functional/integration test reports, agent evaluation report, security review, deployment/rollback plan and operational runbooks.

**Exit criterion:** Both modules complete end-to-end workflows reliably with access control, traceable decisions, recovery and measurable quality.

---

# 4. Recommended implementation order

| Order | Workstream | Dependency |
|---:|---|---|
| 1 | Existing-system analysis and API contracts | Existing platform access |
| 2 | Common agent framework and persistent state | Phase 1 |
| 3 | Supervisor Agent and `fetch_job` integration | Phases 1–2 |
| 4 | Knowledge Processing Agent | Phases 1–3 |
| 5 | Knowledge Validation Agent | Processing outputs and acceptance criteria |
| 6 | Knowledge discovery and selection capability | Knowledge metadata and authorization |
| 7 | Query Understanding & Planning Agent | Supervisor and discovery capability |
| 8 | Retrieval Optimization Agent | Search plan and Search API contract |
| 9 | Answer Generation & Evaluation Agent | Retrieved evidence and provenance |
| 10 | End-to-end integration, evaluation and deployment | All preceding workstreams |

Workstreams may be parallelized after their prerequisites and interfaces are stable.

## 5. Suggested technology stack

Recommendations below must be checked against internal dependency and deployment policies.

| Layer | Suggested technology |
|---|---|
| API layer | FastAPI |
| Agent orchestration | LangGraph or approved internal workflow framework |
| LLM integration | Existing approved LLM endpoint/model gateway |
| Request/response schemas | Pydantic |
| Workflow state | Oracle DB or approved durable state store |
| Asynchronous document processing | Existing Kafka pipeline |
| Document/object storage | Existing MinIO |
| Search and retrieval | Existing Elasticsearch and Vector Service |
| Embeddings | Existing embedding service and approved models |
| Logging/tracing | Structured logs and OpenTelemetry-compatible tracing |
| Testing | Pytest, API integration tests and evaluation datasets |

Do not introduce a second workflow engine or duplicate job-tracking system unless a verified gap justifies it.

## 6. Suggested project structure

This is a proposed structure for the new agentic layer, not a replacement for existing Knowledge APIs, Search APIs or Kafka processor repositories.

```text
agentic_intelligent_search/
|
+-- app/
|   +-- main.py
|
|   +-- agents/
|   |   +-- supervisor/
|   |   |   +-- agent.py
|   |   |   +-- prompts.py
|   |   |   +-- routing.py
|   |   |
|   |   +-- knowledge_processing/
|   |   |   +-- agent.py
|   |   |   +-- prompts.py
|   |   |
|   |   +-- knowledge_validation/
|   |   |   +-- agent.py
|   |   |   +-- quality_checks.py
|   |   |   +-- prompts.py
|   |   |
|   |   +-- query_understanding/
|   |   |   +-- agent.py
|   |   |   +-- knowledge_selection.py
|   |   |   +-- prompts.py
|   |   |
|   |   +-- retrieval_optimization/
|   |   |   +-- agent.py
|   |   |   +-- prompts.py
|   |   |
|   |   +-- answer_generation/
|   |       +-- agent.py
|   |       +-- evaluator.py
|   |       +-- prompts.py
|   |
|   +-- orchestration/
|   |   +-- workflow.py
|   |   +-- state.py
|   |   +-- routing.py
|   |   +-- checkpoints.py
|   |
|   +-- tools/
|   |   +-- knowledge_api.py
|   |   +-- fetch_job_api.py
|   |   +-- search_api.py
|   |   +-- vector_service.py
|   |   +-- knowledge_discovery.py
|   |
|   +-- core/
|   |   +-- llm_client.py
|   |   +-- agent_base.py
|   |   +-- prompt_manager.py
|   |   +-- config.py
|   |   +-- security.py
|   |
|   +-- schemas/
|   |   +-- agent_request.py
|   |   +-- agent_response.py
|   |   +-- workflow_state.py
|   |
|   +-- database/
|   |   +-- models.py
|   |   +-- repository.py
|   |
|   +-- evaluation/
|       +-- datasets/
|       +-- metrics.py
|       +-- test_agents.py
|
+-- tests/
+-- requirements.txt
+-- README.md
```

## 7. Key architectural decisions

| Decision | Recommended direction |
|---|---|
| Business modules | Keep two: Knowledge and Search |
| Logical agents | Six |
| Agent orchestration | Supervisor with explicit workflow state and controlled delegation |
| Job monitoring | Reuse `fetch_job` with bounded polling |
| Processing pipeline | Retain the five Kafka processors and dependencies |
| Knowledge validation | One agent with separate quality and acceptance stages |
| Knowledge selection | Support user-selected, automatic and hybrid modes |
| Retrieval | Reuse the Search API; it continues to use Vector Service and Elasticsearch internally |
| Publication | Respect existing authorized publication/maker-checker contract |
| Workflow persistence | Durable state with restart/reconciliation support |

## 8. Recommended MVP scope

Build a narrow end-to-end path before implementing every advanced capability.

### MVP implementation
1. Supervisor Agent with request routing.
2. Knowledge Processing Agent integrated with Knowledge API.
3. `fetch_job` monitoring.
4. Knowledge Validation Agent with explicit acceptance checks.
5. Knowledge discovery and access filtering.
6. Query Understanding & Planning Agent with knowledge selection.
7. Retrieval Optimization Agent using the Search API.
8. Answer Generation & Evaluation Agent with source citations.

### MVP acceptance criteria
- Create knowledge from PDF documents.
- Execute the existing five-processor pipeline correctly.
- Monitor the job until all required stages complete.
- Handle a failed or delayed job.
- Validate the resulting knowledge.
- Select the correct eligible knowledge base for a query.
- Retrieve relevant chunks.
- Generate an evidence-grounded answer with source references.
- Prevent unauthorized knowledge access.

## 9. Implementation principles

1. **Do not rebuild existing services:** Agents should invoke existing APIs and tools.
2. **Keep agents distinct from processors:** Agents reason and coordinate; processors execute deterministic work.
3. **Persist workflow state:** Restarts must not lose job progress.
4. **Use bounded loops:** Job polling and retrieval refinement need time/iteration limits.
5. **Preserve provenance:** Document IDs, chunk IDs, page numbers and citations must survive retrieval and generation.
6. **Enforce security in backend services:** An LLM's selection is not an authorization decision.
7. **Keep validation auditable:** Record checks, evidence, criteria version and decision.
8. **Respect user intent:** Do not silently broaden explicitly selected knowledge scope.
9. **Prefer deterministic checks:** Reserve LLM judgment for tasks requiring semantic reasoning.
10. **Separate proposed behaviour from existing behaviour:** Confirm API and publication contracts before implementation.

## 10. Final implementation sequence

**Foundation → Supervisor Agent → Knowledge Processing Agent → Knowledge Validation Agent → Knowledge Discovery → Query Understanding & Planning Agent → Retrieval Optimization Agent → Answer Generation & Evaluation Agent → End-to-End Integration → Production Deployment**

This approach incrementally adds agentic reasoning while preserving the two-module architecture, existing APIs, five Kafka processors and retrieval infrastructure.
