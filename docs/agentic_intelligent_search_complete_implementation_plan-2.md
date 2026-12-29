# Agentic Intelligent Search Platform

## Complete Detailed Implementation Plan

**Scope:** Two primary modules --- Knowledge and Search --- coordinated
by a shared Agentic Orchestration Layer.
**Target:** 7 logical agents.
**Status:** Proposed architecture and implementation plan, aligned to the confirmed current Knowledge processing sequence.
**Date:** 4 December 2026.

> **Implementation plan precedence:** The newer
> [`stepwise implementation plan`](agentic_intelligent_search_stepwise_implementation_plan.md)
> is the execution guide and currently specifies six logical agents, including
> one Knowledge Validation Agent. The seven-agent architecture below is an
> earlier proposal retained for reference; do not use its separate Knowledge
> Quality and Checker agents as the current implementation target.

---

## 1. Executive Summary

This document defines a practical architecture for evolving Intelligent
Search into a governed, genuinely agentic enterprise platform.

The platform has exactly two primary business modules:

1. **Knowledge Module:** creates, processes, validates, manages and
   versions searchable knowledge.
2. **Search Module:** understands questions, plans retrieval, retrieves
   evidence, optimizes results and generates grounded answers.

A shared **Agentic Orchestration Layer** coordinates work across both
modules.

Business use cases, conversion requirements, governance requirements and
success measures, including recurring RAG challenges and the platform/API
capabilities needed to address them, are maintained in the
[`Agentic IS business requirements`](agentic_is_business_requirements.md).
For a consolidated, reader-first explanation of the business journeys,
architecture, API boundaries, current implementation status and remaining
decisions, see the
[`Agentic IS human-centred guide`](agentic_intelligent_search_reader_guide.md).

### Target logical agents

    \# Agent                                  Module

---

     1 Knowledge Processing Agent             Knowledge
     2 Knowledge Quality Agent                Knowledge
     3 Checker Agent                          Knowledge
     4 Query Understanding & Planning Agent   Search
     5 Retrieval Optimization Agent           Search
     6 Answer Generation & Evaluation Agent   Search
     7 Supervisor Agent                       Shared

Seven is a target logical-agent count, not a requirement for seven
microservices, model deployments or independent processes. Agents may
share models and infrastructure while retaining separate
responsibilities, contracts and evaluation criteria.

The central principle is:

> Agents make context-dependent decisions and coordinate work;
> deterministic services execute controlled operations; evaluation
> verifies outcomes; governance constrains authority.

## 2. Goals and Non-Goals

### Goals

- Accept user objectives expressed in natural language.
- Make the application itself goal-driven: the Supervisor owns a resumable
  user task, adapts the path as it observes results, and asks the user for
  missing information or decisions when needed.
- Show the active plan, current work, decisions, questions and outcomes in an
  interactive task workspace where the user can answer, correct, approve or
  stop the task.
- Plan multi-step Knowledge and Search tasks.
- Select tools and strategies based on context.
- Execute operations through authorized APIs and services.
- Observe intermediate results and re-plan when justified.
- Evaluate knowledge quality and search-answer quality.
- Support autonomous correction within configured limits.
- Replace routine manual maker-checker validation with an auditable
  Checker Agent decision where policy permits.
- Coordinate Search findings with Knowledge improvement workflows.
- Preserve document provenance, citations, page references and access
  controls.
- Trace agent decisions, tool calls, model versions, approvals and
  outcomes.
- Reuse existing infrastructure where available and suitable.

### Non-goals

- Unrestricted LLM access to databases, object stores, search clusters
  or message brokers.
- Arbitrary SQL or arbitrary code execution by agents.
- Autonomous deletion, permission changes or sensitive production
  publication without authorization.
- One microservice for every agent.
- Treating an LLM-generated score as proof of correctness.
- Replacing deterministic processing and retrieval engines with LLM
  calls.
- Treating a fixed chain of prompts as agentic behaviour.
- Automatically fine-tuning models from unreviewed feedback.

## 3. Architectural Principles

1. **Two business modules only:** Knowledge and Search remain the two
   primary application modules.
2. **Clear agent boundaries:** Each agent has an objective, typed
   inputs/outputs, allowed tools and stopping conditions.
3. **Tool-mediated execution:** Agents invoke permission-controlled
   tools rather than directly accessing infrastructure.
4. **Deterministic execution:** File handling, database transactions,
   extraction, chunking, embeddings, Elasticsearch and Kafka remain
   controlled operations.
5. **Evidence-based decisions:** Consequential decisions include
   reasons and supporting evidence.
6. **Independent checking:** Checker validates actual artifacts against
   source references, configuration snapshots and acceptance criteria.
7. **Bounded autonomy:** Every loop has iteration, time, token, cost
   and action limits.

8. **Human escalation:** Sensitive, uncertain, high-impact or
   repeatedly failing cases are escalated.
9. **Versioned knowledge:** Changes create controlled versions rather
   than silently mutating approved knowledge.
10. **Observability:** Every agent run and tool call is traceable.
11. **No unnecessary agents:** Capabilities that do not need independent
    reasoning remain services or workflow nodes.
12. **Model independence:** Agent logic uses an approved model gateway.

### Application-level agentic experience

Agentic behavior is part of the application interaction model. The user
starts with an outcome such as “make these files searchable” or “find the
policy for this question.” The Supervisor interprets that goal, resolves
missing details, chooses agents and tools, observes their outputs, and adapts
the next step. It may continue, ask, wait for approval, retry within policy,
re-plan or finish. The UI displays this task state and provides the user's
response controls; its content adapts to the current task.

Structured UI controls remain available when they improve clarity, such as
page ranges, extraction settings, knowledge selection, review of a proposed
request, and approval. The Supervisor decides when each control is needed and
records the user's answer in workflow state. API calls remain typed and
permission-checked. The application is agentic through goal interpretation
and adaptive task coordination; routine upload, validation, persistence and
API execution remain controlled operations.

```mermaid
flowchart LR
    U[User goal or new answer] --> W[Interactive task workspace]
    W --> S[Supervisor reads goal and durable state]
    S --> D{Choose next step}
    D -->|Need information| Q[Ask user and wait]
    D -->|Need specialist work| A[Call selected agent]
    D -->|Authorized operation| T[Call typed API tool]
    A --> O[Observe and persist result]
    T --> O
    Q --> S
    O --> S
    D -->|Goal met or blocked| F[Report, escalate or finish]
    F --> W
```

### 3.1 Adaptive decisions and deterministic execution boundary

This architecture is intentionally **hybrid**. “Non-deterministic” applies
to bounded, context-dependent agent decisions; it does not mean that
infrastructure actions or business rules should behave unpredictably.

**Adaptive agent decisions** may vary with the request, authorized
context, available evidence and observed tool results. Examples include
query interpretation, query expansion, subquery selection, retrieval
method selection, evidence sufficiency, supported chunking-strategy
selection, quality diagnosis and whether to re-plan or escalate. These
decisions must be recorded with their inputs, outputs, model/prompt
versions, evidence references and policy result.

**Deterministic controlled execution** remains responsible for
authentication and authorization, schema validation, file and database
operations, PDF extraction, chunking execution, Kafka processing,
parallel-branch joining, the persisted `is_embedding` branch,
Elasticsearch queries, acceptance rules, version promotion and audit
records. Agents can request these operations only through typed,
authorized tools. A model cannot override a failed mandatory check or
grant itself authority.

The agent loop is therefore:

```text
Plan (adaptive) -> Act (authorized tool) -> Observe (persisted result)
-> Evaluate (rules and/or calibrated model) -> Re-plan or complete
```

Do not add randomness merely to make a workflow appear agentic. A fixed
prompt chain with no context-dependent decisions or result-driven
re-planning is still an automated workflow. Conversely, tool execution,
authorization and high-impact transitions must remain reproducible and
auditable even when agent decisions are probabilistic.

## 4. High-Level Architecture

```mermaid
flowchart TB
    U[User / Enterprise Application] --> API[FastAPI Application Layer]
    API --> SO[Supervisor Agent]

    SO --> KP[Knowledge Processing Agent]
    SO --> KQ[Knowledge Quality Agent]
    SO --> CA[Checker Agent]
    SO --> QP[Query Understanding and Planning Agent]
    SO --> RO[Retrieval Optimization Agent]
    SO --> AE[Answer Generation and Evaluation Agent]

    subgraph KM[Knowledge Module]
        KP
        KQ
        CA
        KT[Knowledge Tools and Services]
        KP --> KT
        KQ --> KT
        CA --> KT
    end

    subgraph SM[Search Module]
        QP
        RO
        AE
        ST[Search Tools and Services]
        QP --> ST
        RO --> ST
        AE --> ST
    end

    SO --> STATE[Workflow State and Checkpoints]
    SO --> POLICY[Policy and Authorization]
    SO --> MEMORY[Task and Conversation Memory]

    KP --> SV[Structure Validation Service]

    KT --> ORA[(Oracle)]
    KT --> MINIO[(MinIO)]
    KT --> KA[Knowledge API]
    KA --> DE[Data Extractor Processor]
    DE --> PL[External PDFLens Service]
    PL --> CI[Chunking Processor]
    PL --> VI[Visual Intelligence Processor]
    CI --> DC[Data Consolidator]
    VI --> DC
    DC --> EMB{is_embedding?}
    EMB -->|True| EP[Embedding Processor]
    EMB -->|False| READY[Processing artifacts ready without embeddings]
    EP --> READY
    READY --> KQ
    KQ --> CA
    CA -->|Approved| PUB[Authorized knowledge activation/publication]
    ST --> ES[(Elasticsearch)]
    ST --> ORA
    DC --> MINIO
    DC --> ORA
    EP --> ES
    PUB --> ES

    SO --> OBS[Tracing, Metrics, Audit and Logs]
```

### Logical layers

---

  Layer                               Responsibility

---

  User/API                            Accept requests, authenticate
                                      users, return status/results

  Agentic orchestration               Plan, delegate, coordinate, re-plan
                                      and consolidate

  Knowledge Module                    Create, process, evaluate, check
                                      and manage knowledge

  Search Module                       Understand queries, retrieve
                                      evidence, optimize and answer

  Tool/service layer                  Expose controlled operations to
                                      agents

  Workflow infrastructure             Persist task state and execute
                                      long-running work

  Data infrastructure                 Oracle, MinIO, Elasticsearch and
                                      Kafka, where selected

Governance/observability            Enforce policies and record
                                      decisions and execution
-------------------------------------------------------------

### Deployment guidance

Start with a modular application and scalable worker tier. Do not create
seven independent deployments by default. A practical first deployment
can contain one FastAPI application, one orchestration runtime, two
module packages, shared tool adapters and the required infrastructure.
Split services only when scaling, isolation, security or operational
ownership justifies it.

## 5. Agent Catalogue and Detailed Responsibilities

## 5.1 Knowledge Processing Agent

**Module:** Knowledge
**Objective:** Plan and execute creation of searchable knowledge from
uploaded source documents.

### Responsibilities

- Read the user's knowledge-creation objective and supplied
  configuration.
- Inspect file metadata and profile documents.
- Prepare authorized text and visual inputs for the configured
  organization-hosted Qwen3.5 multimodal deployment. The file adapter must
  use an input form supported by that deployment (for example, extracted
  text plus rendered page images); do not assume a generic LiteLLM chat
  deployment accepts raw PDF uploads.
- Preserve file/page provenance for every supplied text/image input. If
  context or image budgets require sampling, record the omitted pages and
  tell the model the profile is partial; escalate when the omitted content
  could change the strategy decision.
- Identify digital versus scanned PDFs, document type, domain, page
  count, complexity, tables, images, hyperlinks, headers and footers.
- Determine extraction settings using available capabilities.
- Fetch the current chunking strategy master and strategy parameter schema
  through the existing Knowledge APIs.
- Ask Qwen3.5 to propose a document perspective/profile, a strategy ID and
  strategy-specific parameter values selected from the API-provided
  catalogue.
- Validate the proposal's structure with the Structure Validation Service,
  then validate strategy availability and every parameter against the live
  Knowledge API response and deterministic parameter rules.
- Form an explicit plan verdict: `ACCEPTED`, `REJECTED` or `HUMAN_REVIEW`.
  This verdict is produced by application validation and policy, not by the
  model alone.
- Select a supported chunking strategy and parameters only after validation.
- Decide whether embeddings are required.
- Select a compatible, approved embedding model when enabled.
- Create a processing plan with dependencies and expected outputs.
- Submit the validated knowledge-creation request through the Knowledge API; the API creates the knowledge record and initiates the processing job.
- Submit work through the Knowledge API. The Knowledge API owns job creation and dispatch of the existing five-processor pipeline; agents observe it only through the Knowledge job/status APIs.
- Treat PDFLens as an external extraction service invoked by the Data Extractor, not as a Kafka processor.
- Let the Knowledge API and existing pipeline enforce the Chunking/Visual Intelligence join before Data Consolidator proceeds.
- Set the requested `is_embedding` configuration; the Knowledge API/pipeline runs or skips embedding accordingly.
- Observe job and any exposed processor status only through Knowledge job/status APIs.
- Handle recoverable errors through bounded retries or approved
  alternatives.
- Hand artifacts to the Knowledge Quality Agent and Checker Agent.

### Supported chunking strategies

1. Fixed Character
2. Fixed Token
3. Recursive Character
4. Sliding Window
5. Paragraph
6. Section-wise
7. Cross-Document Topic Aligned (CDTA)
8. Entity-Based Chunking

Strategy selection should depend on document structure, intended
retrieval use case, evaluation evidence, cost and operational
constraints. No strategy should be assumed universally best.

### Reusable Knowledge configuration templates

The Knowledge API provides a template resource for saving reusable
configuration presets:

- `POST /api/v1/knowledge/template` saves a named configuration.
- `GET /api/v1/knowledge/template` lists templates; `GET
  /api/v1/knowledge/template/{templateId}` retrieves one.
- `PUT` and `DELETE /api/v1/knowledge/template/{templateId}` update or delete
  a template.

A template stores extraction, chunking, embedding, checker, and operation
settings. It does not store a knowledge name, source file IDs, or page ranges.
To reuse it, the application loads the template, lets the user review its
settings, and combines those settings with the current files and knowledge
name to create a normal knowledge request. There is no separate apply-template
endpoint in the supplied OpenAPI.

Template save/update/delete are explicit user-directed side effects. The
Knowledge Processing Agent may read a user-selected template and treat its
settings as constraints; it should not save or modify templates without an
explicit user request. Revalidate strategy parameters and embedding models
against current catalogues when a saved template is used.

The current OpenAPI omits `extract_footnotes` from both template payload
schemas, despite that flag being part of knowledge creation. Template success
response schemas are also empty, so the template ID and retrieval/list
response shape need API examples before implementing the UI integration. See
[`knowledge_template_api_analysis.md`](knowledge_template_api_analysis.md).

### Agentic application task workspace

Both Knowledge and Search use one goal-driven task workspace. The user starts
from an objective and the Supervisor controls the task lifecycle. The UI
renders task events as they arrive and offers controls that match the current
agent decision: answer a clarification, choose or edit settings, approve a
write action, inspect evidence, retry an allowed step, or stop. The screen
does not force every user through the same ordered set of pages.

For Search, a user can ask a question and optionally restrict knowledge. The
Supervisor and planning agent discover active, authorized knowledge and decide
whether a clarification or selection is needed. The workspace can show the
search plan, selected knowledge and progress, then display the grounded answer
with source references. Retrieval refinement appears only when evidence or
policy calls for another bounded search.

### Knowledge creation in the task workspace

The Knowledge experience starts from a user goal, for example “create
searchable knowledge from these files.” It is not a mandatory wizard with the
same page sequence for every task. The Supervisor determines which information
is already available, asks for missing required details, and chooses when to
show the existing structured controls for page ranges, extraction settings,
embedding and knowledge name.

The workspace presents:

- The user's goal and current task status.
- The current plan and why each next step is needed.
- Agent/API progress and any blockers, without exposing internal secrets.
- A review panel when the agent proposes the document perspective, chunking
  strategy, parameters, or final create request.
- Clear controls to answer a question, edit settings, approve an authorized
  action, request a change, or stop the task.
- Durable history so the task can resume after a pause or application restart.

For example, after file upload the Knowledge Processing Agent retrieves
supported chunking strategies/parameters, profiles the files, asks Qwen3.5 for
a constrained plan, and validates it. The Supervisor shows the proposal when
user review is needed. Once the user accepts the create action, the Knowledge
API starts processing and the workspace follows job progress. After processing,
the Checker Agent evaluates chunks; the knowledge stays `under_review` until
all chunks are approved, then embedding and activation proceed according to
the configured mode. The Supervisor confirms active status before reporting
that the knowledge is searchable.

The interface distinguishes model recommendations from deterministic
validation and API results. The former local UI prototype was removed at the
user's request on 9 December 2026. This describes the intended product
experience, not current source code.

### Inputs

- User objective.
- Uploaded file IDs and page ranges.
- Knowledge creation request.
- Extraction capability catalogue.
- Chunking strategy and parameter schemas.
- Qwen3.5 model/deployment capability and multimodal input constraints.
- Current chunking strategy master and strategy-parameter API responses.
- Knowledge Plan Proposal JSON Schema and validation policy.
- Approved embedding model catalogue.
- Project/realm scope and user permissions.
- Applicable template configuration, if supported.

### Outputs

- Processing plan.
- Document perspective/profile and structured plan proposal.
- Structure validation result and live-catalogue validation verdict.
- Extraction settings.
- Strategy and parameters.
- Embedding decision/model ID.
- Processing job ID.
- Artifact references.
- Per-stage status, warnings and failures.
- Configuration snapshot/version.

### Illustrative tools

- `get_file_metadata(file_id)`
- `profile_document(file_id, page_range)`
- `get_extraction_capabilities()`
- `get_chunking_strategies()`
- `get_chunking_parameter_schema(strategy_id)`
- `prepare_multimodal_file_inputs(file_ids, page_ranges)` — returns authorized,
  size-bounded text/image references supported by the configured model API.
- `validate_plan_structure(proposal, schema_name, schema_version)` — calls the
  Structure Validation Service's validate-only operation.
- `validate_plan_against_catalogue(proposal, strategy_master, parameter_schema)`
  — deterministic check against the current Knowledge API responses.
- `get_approved_embedding_models()`
- `create_knowledge(knowledge_request)` — Knowledge API entry point; creates knowledge and starts the job.
- `get_processing_job_status(job_id)` — includes processor-level status.
- `get_extraction_artifacts(job_id)` — returns references produced through Data Extractor and external PDFLens.
- `get_chunking_status(job_id)` / `get_visual_intelligence_status(job_id)` — observe the parallel branches.
- `get_consolidation_status(job_id)` — observe the join after both branches complete.
- `get_embedding_status(job_id)` — applicable when `is_embedding=true`; otherwise return not-required/skipped.
- `retry_processing_stage(job_id, stage, approved_parameters)`
- `get_processing_job_status(job_id)`
- `retry_processing_stage(job_id, stage, approved_parameters)`

### Boundaries

The agent may choose approved configurations and invoke authorized
processing tools. It must not change global model registries, modify
production index mappings directly, bypass file access checks, change
source files or publish production knowledge solely on its own
authority.

Qwen3.5 output is a proposal, not an approval. Treat document text and
images as untrusted input; the model may not choose outside the supplied
strategy catalogue, bypass parameter validation, or authorize processing.
If multimodal input cannot be prepared within deployment limits, use the
approved extraction/profile path or request human review.

### Success measures

Processing completion rate, extraction completeness, chunk quality,
embedding compatibility, processing time/cost and retry rate.

## 5.2 Knowledge Quality Agent

**Module:** Knowledge
**Objective:** Assess generated knowledge quality and identify
evidence-backed improvements.

### Responsibilities

- Evaluate extraction completeness against source documents and
  extraction metadata.
- Detect missing or duplicated content.
- Evaluate chunk coherence and semantic completeness.
- Identify fragmented sections, entities or contextual relationships.
- Assess overlap and redundancy.
- Verify page references and source traceability.
- Assess metadata consistency.
- Check embedding coverage and compatibility.
- Run representative retrieval evaluations where datasets are
  available.
- Compare candidate chunking configurations using a defined dataset.
- Identify likely root causes of poor quality.
- Recommend corrective actions to the Knowledge Processing Agent.
- Produce an evidence-backed report for the Checker Agent.

### Evaluation dimensions

---

  Dimension                           Example evaluation

---

  Extraction completeness             Expected source content is
                                      represented

  Content integrity                   No unexplained corruption or
                                      truncation

  Chunk coherence                     Chunks retain meaningful context

  Context preservation                Important sections are not split
                                      harmfully

  Redundancy                          Duplicate or excessive overlap is
                                      identified

  Metadata integrity                  Document IDs and page references
                                      are valid

  Entity coverage                     Relevant entities and context are
                                      preserved

  Embedding coverage                  Eligible chunks have compatible
                                      embeddings when required

Retrieval usefulness                Representative questions retrieve
                                      relevant evidence
-------------------------------------------------------

### Inputs

Source document references, extraction artifacts, chunk set and
metadata, embedding metadata, processing configuration, evaluation
dataset and quality thresholds.

### Outputs

Quality assessment, dimension-level metrics, issues and severity,
evidence references, root-cause hypotheses, recommendations, confidence
and limitations.

### Illustrative tools

- `get_source_document_artifacts(knowledge_id)`
- `get_chunk_set(knowledge_id, version_id)`
- `get_chunk_metadata(chunk_id)`
- `compare_source_and_extraction(file_id, artifact_id)`
- `evaluate_chunk_coherence(chunk_set_id)`
- `detect_duplicate_chunks(chunk_set_id)`
- `evaluate_metadata_integrity(knowledge_id)`
- `run_retrieval_quality_evaluation(knowledge_version_id, dataset_id)`
- `submit_quality_report(knowledge_id, report)`

### Boundaries

This agent diagnoses and recommends; it does not independently approve
production publication. It must distinguish measured results from
model-generated hypotheses.

### Success measures

Issue detection precision/recall, agreement with reviewed assessments,
reduction in repeated defects and improvement after accepted
recommendations.

## 5.3 Checker Agent

**Module:** Knowledge
**Objective:** Independently verify that a knowledge version meets
mandatory acceptance criteria and decide whether it can proceed, must be
rejected or requires human review.

This agent evolves the existing maker-checker concept. It replaces
routine manual checking only where policy permits; it does not eliminate
human accountability for high-impact decisions.

### Responsibilities

- Retrieve the immutable processing configuration snapshot.
- Independently verify expected processing-stage completion.
- Verify actual outputs against the approved configuration.
- Check document and page coverage.
- Validate extraction artifacts and mandatory metadata.
- Validate chunk integrity, identifiers and source traceability.
- Validate embedding coverage and compatibility when enabled.
- Verify mandatory Knowledge Quality thresholds.
- Identify critical failures, unresolved warnings and incomplete
  processing.
- Check completion of corrective actions from previous validation.
- Produce a structured decision with evidence.
- Route uncertain, sensitive or policy-defined cases to a human
  reviewer.
- Revalidate after correction or reprocessing.
- Preserve the decision and evidence in an audit record.

### Decision statuses

---

  Status                  Meaning                 Next action

---

  `APPROVED`              Mandatory checks pass   Continue to authorized
                          and policy permits      activation/publication
                          automated approval

  `REJECTED`              One or more mandatory   Return affected stages
                          checks fail             for correction

`HUMAN_REVIEW`          Evidence is ambiguous,  Assign to authorized
                          confidence is           reviewer
                          insufficient or policy
                          requires a person
-------------------------------------------

An aggregate score must never override a critical failure.

### Inputs

Knowledge ID/version, source file references, configuration snapshot,
extraction/chunking/embedding artifacts, Knowledge Quality report,
acceptance criteria, policy and previous checker decisions.

### Outputs

Decision status, check-by-check results, failed criteria, evidence
references, corrective actions, human-review reason, checker
version/timestamp and audit record ID.

### Illustrative output

```json
{
  "knowledge_id": "KNOW_001",
  "version_id": "VER_001",
  "decision": "REJECTED",
  "checks": {
    "processing_completion": {"status": "PASSED"},
    "extraction_completeness": {"status": "PASSED"},
    "chunk_integrity": {
      "status": "FAILED",
      "issues": [{
        "code": "CHUNK_CONTEXT_FRAGMENTATION",
        "severity": "HIGH",
        "evidence": ["chunk_101", "chunk_102"],
        "description": "A required section lost context across chunks."
      }]
    },
    "metadata_integrity": {"status": "PASSED"},
    "embedding_coverage": {"status": "PASSED"}
  },
  "required_actions": [{
    "stage": "chunking",
    "action": "REPROCESS",
    "reason": "Correct the identified context fragmentation."
  }],
  "human_review_required": false
}
```

### Independence requirements

- Validate actual artifacts; do not simply trust the maker's
  completion message.
- Use independent validation functions and mandatory rules.
- Do not approve unverified claims.
- Make decisions reproducible from stored evidence, rules and version
  information.
- Use deterministic validators or independent test procedures for
  high-risk checks instead of relying only on the same LLM that
  produced the original output.

### Success measures

False-approval rate, false-rejection rate, agreement with authorized
reviewers, repeated defect rate, validation time, escalation rate and
audit completeness.

## 5.4 Query Understanding & Planning Agent

**Module:** Search
**Objective:** Interpret the user's question and produce a structured,
executable retrieval plan.

### Responsibilities

- Understand user intent and classify query type.
- Extract entities, dates, topics, document types and constraints.
- Resolve references using authorized conversation context.
- Detect ambiguity and decide whether clarification is needed.
- Identify relevant knowledge bases based on permissions and query
  scope.
- Reformulate queries where useful.
- Generate query expansions and subqueries.
- Apply HyDE only when appropriate and supported.
- Determine whether one-step or multi-step retrieval is required.
- Produce a structured retrieval plan.

### Inputs

User question, authorized conversation context, user scope,
knowledge-base metadata, search configurations, supported retrieval
methods and planning limits.

### Outputs

Intent classification, entities/constraints, selected knowledge sources,
original and reformulated queries, subqueries/dependencies, metadata
filters, candidate retrieval methods, expected evidence and answer
format, clarification requirement.

### Illustrative tools

- `get_authorized_knowledge_bases(user_context)`
- `get_knowledge_metadata(knowledge_id)`
- `get_search_configuration(knowledge_id, search_config_id)`
- `extract_query_entities(query)`
- `expand_query(query, context)`
- `generate_subqueries(query, plan_type)`
- `resolve_conversation_reference(reference, context)`

### Boundaries

The agent must not bypass access controls or infer access from a
knowledge-base name. Query expansion must preserve user intent.

### Success measures

Intent classification, entity extraction, plan quality, subquery
usefulness, execution success and unnecessary retrieval reduction.

## 5.5 Retrieval Optimization Agent

**Module:** Search
**Objective:** Execute the retrieval plan and improve evidence
relevance, coverage and ranking within defined limits.

### Responsibilities

- Select or apply approved lexical, semantic, hybrid or custom
  retrieval.
- Execute BM25 and KNN retrieval.
- Combine result sets using RRF where configured.
- Apply authorized metadata and access-control filters.
- Determine or tune match count and supported thresholds within policy
  limits.
- Evaluate relevance and coverage.
- Rerank candidates using an approved reranker where available.
- Identify missing evidence, duplicate results and conflicting source
  coverage.
- Request additional retrieval or execute dependent subqueries.
- Compare retrieval outcomes when multiple methods are tested.
- Stop when evidence is sufficient, an iteration limit is reached or
  budget is exhausted.
- Return ranked evidence with provenance.

### Inputs

Structured retrieval plan, authorized knowledge IDs, search
configurations, queries/subqueries, budgets and approved retrieval
tools.

### Outputs

Ranked chunks/documents, source IDs, page references, retrieval
method/parameters, scores where available, evidence coverage,
limitations and execution trace.

### Illustrative tools

- `lexical_search(index_name, query, filters, size)`
- `semantic_search(index_name, vector, filters, size)`
- `hybrid_search(index_name, lexical_query, vector_query, filters, size)`
- `custom_query(index_name, approved_query_template, parameters)`
- `rerank_results(query, candidates, model_id)`
- `retrieve_document_context(document_id, page_range)`
- `get_search_execution_status(execution_id)`

### Boundaries

Every retrieval operation must enforce user authorization. The agent
cannot broaden access to obtain more results. Custom queries must use
validated query contracts. Retrieval loops must have explicit budgets.
Scores from different models should not be treated as comparable unless
calibrated.

### Success measures

Recall@k, precision@k, nDCG@k, MRR where appropriate, evidence coverage,
latency, cost, iterations and unauthorized-result leakage (target:
zero).

## 5.6 Answer Generation & Evaluation Agent

**Module:** Search
**Objective:** Generate a useful answer grounded in retrieved evidence
and verify that its claims are adequately supported.

### Responsibilities

- Organize evidence by subquestion, topic, date and source.
- Synthesize evidence from multiple chunks and documents.
- Generate a response in the requested format.
- Attach citations and page references to supported claims.
- Identify conflicting, incomplete or outdated evidence.
- Separate facts from interpretation or inference.
- Evaluate factual support and citation correctness.
- Detect unsupported claims and likely hallucinations.
- Assess evidence sufficiency.
- Request additional retrieval when a material gap can reasonably be
  addressed.
- Abstain or communicate limitations when evidence remains
  insufficient.
- Return the final answer and evaluation report.

### Evaluation dimensions

  Dimension              Question

---

  Groundedness           Are claims supported by retrieved evidence?
  Citation correctness   Does each citation support its claim?
  Completeness           Does the answer address all parts of the query?
  Relevance              Does it address the user's actual intent?
  Consistency            Are contradictions handled transparently?
  Temporal accuracy      Are dates and versions represented correctly?
  Access compliance      Is the answer based only on authorized evidence?

### Inputs

Original question, query plan, ranked evidence, source metadata/page
references, response format, quality thresholds and permitted
conversation context.

### Outputs

Final grounded answer, claim-to-source mapping, evaluation results,
limitations/contradictions and abstention or additional-retrieval
recommendation.

### Boundaries

Never invent citations, misrepresent a source or conceal contradictory
evidence. Abstain or qualify the response when evidence is insufficient.

### Success measures

Answer correctness, groundedness, citation precision/coverage,
completeness, abstention quality and human-review agreement.

## 5.7 Supervisor Agent

**Module:** Shared Agentic Orchestration Layer
**Objective:** Coordinate tasks, select agents, manage dependencies and
complete user objectives within policy and execution limits.

### Responsibilities

- Understand the overall user objective.
- Determine whether the task requires Knowledge, Search or both.
- Create a high-level plan.
- Delegate to specialist agents.
- Maintain workflow state and dependencies.
- Monitor agent results and tool status.
- Decide whether to proceed, retry, re-plan or request human
  intervention.
- Coordinate cross-module operations.
- Enforce budgets and invoke policy/authorization services before
  consequential actions.
- Consolidate outputs into a coherent result.
- Provide task progress and final summaries.
- Persist execution traces and outcomes.

### Inputs

User objective, authenticated user/scope, agent/tool registry, workflow
state, policy decisions, agent outputs, budgets and deadlines.

### Outputs

Execution plan, delegation requests, state transitions, replanning
decisions, escalations, final result and audit summary.

### Boundaries

The Supervisor is not an unrestricted superuser. It cannot grant
permissions, bypass policy or directly perform privileged infrastructure
operations.

### Success measures

End-to-end completion, correct delegation, replanning success, recovery,
latency, cost, policy compliance and trace completeness.

## 6. Shared Capabilities That Should Not Be Separate Agents

---

  Capability              Implementation           Reason

---

  Memory management       Shared memory/context    Infrastructure
                          service                  capability

  Authorization           Identity and             Deterministic
                          access-control service   enforcement

  Governance              Policy engine            Policy must not depend
                                                   solely on LLM decisions

  Workflow state          Orchestrator state store Tracks execution and
                                                   checkpoints

  Human approval          Approval workflow/UI     Preserves
                                                   accountability

  Observability           Tracing, metrics and     Cross-cutting
                          logs                     infrastructure

  Agent/tool registry     Registry/configuration   Maintains approved
                          service                  capabilities

  Structure validation   Existing Structure       Validates the shape and
                         Validation Agent as a     types of model-proposed
                         supporting service        JSON; not an eighth
                                                  logical agent

  Model serving           Approved model gateway   Centralizes model
                                                   access

  Evaluation datasets     Evaluation               Reproducible tests
                          service/repository

Audit                   Protected audit storage  Accountability
---------------------------------------------------------------

## 7. End-to-End Knowledge Workflow

```mermaid
flowchart TD
    A[User submits knowledge request and files] --> B[Supervisor Agent]
    B --> C[Knowledge Processing Agent]
    C --> D[Authorize files and prepare supported multimodal inputs]
    D --> E[Fetch chunking strategy master and parameter schemas via Knowledge APIs]
    E --> F[Qwen3.5 proposes perspective, strategy ID, parameters and rationale]
    F --> G[Structure Validation Service checks JSON structure]
    G --> H[Deterministic live-catalogue and policy validation]
    H --> I{Plan verdict}
    I -->|Accepted| J[Knowledge API creates knowledge and initiates job]
    I -->|Rejected| X[Return validation errors for bounded replanning]
    I -->|Human review| Y[Authorized reviewer]
    X --> C
    J --> K[Data Extractor Processor]
    K --> L[External PDFLens Service]
    L --> M[Chunking Processor]
    L --> N[Visual Intelligence Processor]
    M --> O[Data Consolidator]
    N --> O
    O --> P{is_embedding?}
    P -->|True| Q[Embedding Processor]
    P -->|False| R[Embedding stage skipped / not required]
    Q --> S[Processing outputs available]
    R --> S
    S --> T[Knowledge Quality Agent]
    T --> U[Quality report]
    U --> V[Checker Agent]
    V --> W{Checker decision}
    W -->|Approved| A1[Authorized activation / publication]
    W -->|Rejected| B1[Corrective action and targeted reprocessing]
    B1 --> C
    W -->|Human review| C1[Authorized reviewer]
    C1 --> D1{Reviewer decision}
    D1 -->|Approve| A1
    D1 -->|Return| B1
    A1 --> E1[Knowledge version available to Search]
```

### Detailed sequence

1. User submits the knowledge-creation request and selected source files.
2. The Supervisor Agent classifies the request as a Knowledge task and delegates planning to the Knowledge Processing Agent.
3. The Knowledge Processing Agent authorizes the files, profiles them and prepares only model-supported multimodal inputs. The configured LiteLLM deployment alias routes to the organization-approved Qwen3.5 model.
4. Before asking Qwen to select a chunking plan, the agent retrieves the current chunking strategy master and the parameter schema for each candidate strategy through the existing Knowledge APIs.
5. Qwen proposes a structured document perspective/profile, strategy ID, strategy-specific parameter values, rationale and warnings. The proposal is not an approval and may not introduce catalogue values that were not supplied.
6. The Structure Validation Service validates the candidate JSON against a versioned Knowledge Plan Proposal schema. It returns validated data or structured field errors; it does not decide whether the selected strategy is currently allowed by Oracle.
7. Intelligent Search performs deterministic semantic validation against the live strategy master, parameter API response, request constraints and policy. The resulting verdict is `ACCEPTED`, `REJECTED` or `HUMAN_REVIEW`. Only `ACCEPTED` plans may proceed. Replanning is bounded and must use fresh catalogue data.
8. The agent submits the accepted request and immutable plan/configuration snapshot to the existing Knowledge API. The API creates the knowledge record and initiates the processing job; it remains the system entry point for knowledge creation.
9. The Data Extractor Processor starts and invokes the external PDFLens service for document extraction and extraction-artifact generation.
10. After PDFLens completes, the Chunking Processor and Visual Intelligence Processor execute in parallel on their respective inputs/artifacts.
11. The Data Consolidator waits for both parallel branches to complete, then consolidates their outputs.
12. The workflow evaluates `is_embedding`: when true, the Embedding Processor runs; when false, the embedding stage is explicitly skipped/not required.
13. The processing workflow reports its outputs and processor/job statuses to the orchestration layer. Persist artifact references and the immutable configuration snapshot.
14. Knowledge Quality Agent evaluates the available extraction, chunking, visual-intelligence, consolidation and (when enabled) embedding outputs.
15. Checker Agent independently validates mandatory criteria, including conditional embedding checks only when embeddings were requested.
16. Approved tasks proceed to authorized activation/publication; rejected tasks receive targeted corrective actions; uncertain or policy-sensitive tasks are escalated.
17. Final knowledge version, processing trace and checker/audit record are stored.

### Agent decision points and fixed execution contract

The numbered sequence above describes the normal path, not a script that
must be followed regardless of evidence. The Knowledge Processing Agent
may choose among supported configurations based on document profile,
request constraints, approved capability catalogues and prior
evaluation evidence. It may propose a bounded alternative when a stage
fails, but may not invent an unsupported strategy or alter a persisted
configuration during retry. After observing job results, the Supervisor
may continue, retry a transient failure, request a new plan, or escalate.
The service still executes the confirmed processor topology: Data
Extractor/PDFLens, parallel Chunking and Visual Intelligence, a join in
Data Consolidator, and conditional Embedding Processor.

Quality and Checker outputs must influence the next transition. A
rejection should produce typed corrective actions tied to evidence and
affected stages; it must not automatically trigger an unbounded full
reprocessing cycle. Deterministic acceptance criteria and policy decide
whether the resulting version may proceed to activation.

### Reprocessing rules

- Reprocess only affected stages when dependencies permit.
- If an upstream artifact changes, invalidate dependent downstream
  artifacts.
- Preserve previous versions and checker decisions.
- Set a maximum number of autonomous correction cycles.
- Escalate repeated failures.
- Never silently replace approved production knowledge.

## 8. End-to-End Search Workflow

```mermaid
flowchart TD
    A[User submits natural-language query] --> B[Supervisor Agent]
    B --> C[Query Understanding and Planning Agent]
    C --> D[Structured retrieval plan]
    D --> E[Retrieval Optimization Agent]
    E --> F[Lexical / Semantic / Hybrid retrieval]
    F --> G[Filter and rerank evidence]
    G --> H[Answer Generation and Evaluation Agent]
    H --> I{Evidence and answer sufficient?}
    I -->|Yes| J[Return grounded answer with citations]
    I -->|More retrieval useful| K[Request additional retrieval]
    K --> E
    I -->|Cannot resolve| L[Qualified answer or abstention]
```

### Detailed sequence

1. User submits a question.
2. API authenticates user and establishes authorized knowledge scope.
3. Supervisor delegates to Query Understanding & Planning Agent.
4. Agent identifies intent, entities, constraints and subqueries.
5. It creates a structured retrieval plan.
6. Retrieval Optimization Agent executes approved retrieval.
7. Results are filtered, merged and reranked.
8. Answer Generation & Evaluation Agent synthesizes evidence.
9. It checks citations, support, completeness and contradictions.
10. If a material evidence gap remains and budget permits, it requests
    another retrieval iteration.
11. It returns a grounded answer or communicates limitations/abstains.
12. Permitted feedback may be captured for later evaluation.

### Adaptive retrieval loop

The retrieval method, query variants, subqueries, filters and result
count are selected from the structured plan and current evidence, within
the user's authorized scope and configured limits. After each retrieval,
the agent observes result coverage, provenance, relevance signals and
execution status. The Answer Generation & Evaluation Agent may request a
specific additional retrieval when it identifies a material, addressable
evidence gap. The Supervisor checks authorization and remaining budgets
before dispatching it. The loop stops when evidence is sufficient, no
useful authorized action remains, clarification is needed, or an
iteration/time/cost limit is reached. It then returns a cited answer,
qualified result or abstention.

This loop is adaptive rather than a fixed sequence of predetermined
searches. Retrieval tools themselves remain deterministic executions
under their validated query contracts; the agent's choices about which
tool to call next may vary by task and observed results.

## 9. Cross-Module Feedback and Continuous Improvement

A key differentiator is Search identifying knowledge issues and
initiating controlled Knowledge improvement.

### Example

Search evaluation repeatedly identifies that relevant regulatory
information is fragmented across chunks.

```mermaid
sequenceDiagram
    participant User
    participant Supervisor
    participant Search as Search Agents
    participant Quality as Knowledge Quality Agent
    participant Processing as Knowledge Processing Agent
    participant Checker as Checker Agent

    User->>Supervisor: Ask regulatory questions
    Supervisor->>Search: Plan and execute retrieval
    Search-->>Supervisor: Poor evidence coverage and examples
    Supervisor->>Quality: Investigate knowledge quality
    Quality-->>Supervisor: Chunk fragmentation diagnosis
    Supervisor->>Processing: Create candidate chunking improvement
    Processing-->>Supervisor: Candidate knowledge version
    Supervisor->>Checker: Validate candidate
    Checker-->>Supervisor: Decision and evidence
    Supervisor->>Search: Evaluate candidate version
    Search-->>Supervisor: Before/after metrics
    Supervisor-->>User: Improvement report or escalation
```

### Rules

- Search agents must not directly mutate Knowledge artifacts.
- Search evaluation supplies failed queries and evidence examples.
- Knowledge Quality Agent diagnoses the issue.
- Knowledge Processing Agent creates a candidate version.
- Checker Agent validates it.
- Search evaluation compares candidate and baseline using the same
  dataset.
- Promotion requires configured thresholds and authorization.
- Preserve rollback capability.

A candidate must not be promoted merely because one metric improves.
Define guardrails for target quality, regressions, provenance, access
control, processing cost and latency.

## 10. Agent Contracts and Shared State

Agents communicate through versioned, typed contracts rather than
unconstrained natural-language messages alone.

The first implementation of this shared foundation is tracked in
[`phase_2_common_agentic_foundation.md`](phase_2_common_agentic_foundation.md).
Its current Pydantic contracts are in
`intelligent_search/core/contracts.py`; its local durable task/event store
uses SQLAlchemy ORM mappings in `intelligent_search/database/models.py` and
the store adapter in `intelligent_search/core/state_store.py`. This runtime is being
built independently of Knowledge and Search API response gaps. The examples
below remain illustrative until the agent-specific contracts are finalized.

### Common agent request

```json
{
  "task_id": "TASK_001",
  "run_id": "RUN_001",
  "parent_run_id": null,
  "agent_name": "knowledge_processing_agent",
  "objective": "Create searchable knowledge from supplied files",
  "user_id": "USER_REFERENCE",
  "project_scope": "PROJECT_REFERENCE",
  "input_refs": [],
  "constraints": {
    "max_iterations": 3,
    "max_tool_calls": 30,
    "max_execution_seconds": 1800
  },
  "policy_context_ref": "POLICY_CONTEXT_REFERENCE",
  "correlation_id": "CORRELATION_REFERENCE"
}
```

### Common agent result

```json
{
  "task_id": "TASK_001",
  "run_id": "RUN_001",
  "agent_name": "knowledge_processing_agent",
  "status": "completed",
  "summary": "Processing completed with warnings",
  "output_refs": [],
  "decisions": [],
  "warnings": [],
  "errors": [],
  "metrics": {},
  "requires_human_action": false
}
```

The reference strings are illustrative placeholders; use generated
identifiers in implementation.

### State to persist

- Task ID and run ID.
- User and project scope.
- Current workflow node.
- Agent invocation status.
- Input/output references.
- Tool-call history.
- Retry and iteration counters.
- Budget consumption.
- Approval state.
- Errors and warnings.
- Final outcome.

Do not rely on an in-memory conversation for long-running Knowledge
jobs.

## 11. Suggested API Design

Exact naming should follow application conventions.

### Agentic task APIs

---

  Method                  Endpoint                                   Purpose

---

  POST                    `/api/v1/agentic/tasks`                    Submit a
                                                                     natural-language or
                                                                     structured task

  GET                     `/api/v1/agentic/tasks/{task_id}`          Retrieve task status
                                                                     and summary

  GET                     `/api/v1/agentic/tasks/{task_id}/events`   Retrieve execution
                                                                     events

  POST                    `/api/v1/agentic/tasks/{task_id}/input`    Submit an answer,
                                                                     correction or decision

  POST                    `/api/v1/agentic/tasks/{task_id}/cancel`   Request cancellation

  POST                    `/api/v1/agentic/tasks/{task_id}/resume`   Resume a paused task
                                                                     where allowed

GET                     `/api/v1/agentic/agents`                   List available
                                                                     agents/capabilities
----------------------------------------------------------------------------------------

These are proposed Agentic IS application endpoints, not routes in the
existing Knowledge or Search OpenAPI files. They let the user interact with
one durable task while the Supervisor adapts its next step.

### Knowledge APIs

The currently supplied Knowledge API contract is documented in
[`knowledge_api_openapi_analysis.md`](knowledge_api_openapi_analysis.md).
User-provided live examples confirm that `POST /api/v1/knowledge/create`
returns both `job_id` and `knowledge_id`, `GET /api/v1/knowledge/fetchJob`
returns job and per-stage progress, and the file download endpoint returns
PDF bytes (`application/pdf`). The Checker Agent records per-chunk decisions
through `PUT /api/v1/knowledge/{knowledgeId}/chunks`. The knowledge remains
`under_review` until every chunk is approved; only then is the complete
knowledge approved. Embedding runs after complete approval when enabled,
followed by activation; without embedding, activation follows complete
approval. Knowledge is searchable only when `/api/v1/knowledge/get` reports
`status: "active"` and `is_active: true`. The runtime `fetchJob.status_id` is
a string label such as `in_progress` or `failed`; use that field value when
interpreting job records. The OpenAPI route
table below is an earlier proposed design and must not be
mistaken for the live API contract.

---

  Method                  Endpoint                                       Purpose

---

  POST                    `/api/v1/knowledge`                            Create knowledge

  GET                     `/api/v1/knowledge/{knowledge_id}`             Retrieve metadata

  GET                     `/api/v1/knowledge/{knowledge_id}/status`      Processing status

  GET                     `/api/v1/knowledge/{knowledge_id}/quality`     Quality report

  GET                     `/api/v1/knowledge/{knowledge_id}/checks`      Checker report

  POST                    `/api/v1/knowledge/{knowledge_id}/reprocess`   Controlled reprocessing

  POST                    `/api/v1/knowledge/{knowledge_id}/approve`     Record authorized
                                                                         approval

  POST                    `/api/v1/knowledge/{knowledge_id}/reject`      Record authorized
                                                                         rejection

GET                     `/api/v1/knowledge/{knowledge_id}/versions`    List versions
-----------------------------------------

### Knowledge planning capability APIs

The Knowledge Processing Agent calls both read-only capability endpoints
before Qwen3.5 proposes a plan:

| Method | Relative route (under `/api/v1/knowledge`) | Response |
|---|---|---|
| GET | `/master/strategy` | Array of `{strategy_id, strategy_name, strategy_description}` |
| GET | `/master/strategyParam` | Array of `{strategy_id, params: [{param_id, param_name, value?}]}` |

The file-upload API is `POST /api/v1/knowledge/files/upload` under the configured origin. It
accepts multipart form data with repeated `files` parts (the API schema calls
this a `files` array of strings) and returns `status`, optional `message`, `results` containing `file_id`,
`file_name`, and `file_ver_id`, plus per-file `failures` when present. A
success response with `status: "success"` and `results` may omit `failures`;
the client treats that as an empty failure list.

After upload, planning downloads each stored document using
`GET /api/v1/knowledge/files/download/{fileId}`. Configure
`KNOWLEDGE_API_DOWNLOAD_PATH_TEMPLATE` (default
`/api/v1/knowledge/files/download/{file_id}`). The backend authenticates this
request with the Knowledge JWT, validates the PDF, checks the selected page
range against the downloaded document's actual page count, and renders those
pages for multimodal analysis. The browser sends only the returned file IDs,
page ranges, and configuration to `POST /api/plan`; it does not resend PDF
bytes after upload.

The supplied strategy master currently contains IDs 1 Section-Wise, 2
Paragraph, 3 Recursive, 5 Sliding-Window, 6 Fixed-Character, 7 Fixed-Token,
8 CDTA, and 12 Entity. The catalogue adapter accepts positive IDs encoded as
JSON integers, digit-only strings, or finite whole-number floats and normalizes them to integers internally;
booleans, decimal strings, and non-positive values are rejected with the
response field identified. The embedding model GET route is `/master/model` under the same base path. Its
response is an array of `{model_id, model_name, dimensions, model_path,
model_description}`. The UI loads this catalogue live; the selected numeric ID
is serialized as a string because `embedding_model_id` in the create body is a
string.

The supplied parameter response maps ID 2 to
`gap_size`; ID 3 to `chunk_size` and `separator` (allowed values `,`, `.`,
`/n`, `/n/n`); ID 5 to `chunk_size`, `window_size`, and
`skip_redundant_end`; ID 6 to `chunk_size`; and ID 7 to `chunk_size` and
`tokenizer_type` (allowed values `nltk`, `bert`). The response currently has
no parameter rows for IDs 1, 8, or 12. Treat these as having no configurable
parameters only if confirmed by the API owner; do not infer undocumented
requirements.

Configure the API origin, base path, master endpoint path, parameter endpoint
path, authentication settings and timeout through environment configuration
(`.env` locally, secret manager/environment variables in managed deployments).
The configured origin is `https://knowledge-api-ai-platform-dev.apps.ocpvclidev.rebit.org.in` and the base path is `/api/v1/knowledge`; the JWT remains to be provided. Keep these settings separate from capability data: the
strategy master and parameter values are fetched at runtime and must not be
copied into `.env`. `KnowledgeCatalogueClient` implements these two GET calls,
bearer-token authentication, JSON-array parsing, and a live schema keyed by
strategy ID.

The implementation template uses `KNOWLEDGE_API_ORIGIN`,
`KNOWLEDGE_API_BASE_PATH`,
`KNOWLEDGE_API_CHUNKING_STRATEGY_MASTER_PATH`,
`KNOWLEDGE_API_CHUNKING_STRATEGY_PARAMS_PATH`,
`KNOWLEDGE_API_AUTH_HEADER`, `KNOWLEDGE_API_AUTH_SCHEME`,
`KNOWLEDGE_API_TOKEN` and `KNOWLEDGE_API_TIMEOUT_SECONDS`. Local values are
documented in `.env.example`; never commit populated credentials.

Use the returned integer identifiers and parameter definitions as the allowlist
for the model prompt. Accept parameter names and supplied enum values only. The
response does not define parameter types, requiredness, or numeric ranges; do
not invent those validation rules. Re-fetch or verify the catalogue before
submission if it may have changed during planning. Persist a version/hash or
snapshot reference to the catalogue responses with the accepted plan.


For Knowledge API HTTP 401, verify the current JWT in `KNOWLEDGE_API_TOKEN`,
the configured auth scheme, and that the token is stored without a `Bearer`
prefix (the client adds it). Process environment variables override `.env`.
HTTP 403 indicates an accepted credential may lack catalogue read permission.

### Local UI planning integration (prototype removed)

The former local UI prototype exposed `GET /api/health`,
`GET /api/capabilities`, `POST /api/upload`, `POST /api/plan`, and
`GET /api/tasks/{task_id}`. Its source was removed at the user's request on
9 December 2026. Selecting
PDFs calls the local upload route, which forwards the files as repeated
multipart `files` fields to `POST /api/v1/knowledge/files/upload`. It returns the real
`file_id`, `file_ver_id`, and a page count measured from each PDF. The UI sets
page-range bounds from that measured count. Upload responses with per-file
failures remain visible and block planning for those files. The response parser
accepts the actual successful response (including an omitted `failures` array)
or a gateway `data` wrapper; shape
errors identify missing fields and available key names without printing file IDs.
The plan endpoint accepts the Knowledge file IDs and page ranges, downloads the
stored PDFs through the authenticated file-download API, renders the selected
pages as images, and passes those images plus file
metadata and capability schemas to the configured LiteLLM model. The planner
returns a document perspective, strategy ID, parameters, extraction/embedding
choices, rationale, and warnings; the Knowledge Processing Agent validates
those values before the UI displays the generated request body. User-selected
extraction and embedding settings are enforced as constraints.
In that prototype, the request entered `OrchestratorAgent`, which recorded a task in the local
SQLite workflow store, delegates the planning task to
`KnowledgeProcessingAgent`, and records `received`, `delegated`,
`in_progress`, `plan_ready`, or `failed` state. The returned task ID is shown
in the UI and can be queried through `GET /api/tasks/{task_id}`. The default
store is `.local/workflows.sqlite3`, configurable with
`AGENTIC_WORKFLOW_DB_PATH`; `.local/` is ignored by Git and excluded from the
project ZIP. This local store demonstrates lifecycle state and is not a
replacement for the production durable orchestration store or Oracle schema.
The Knowledge Processing Agent also builds and revalidates the final create
request body from its plan and the live catalogue. It remains a review-only
preview: the create endpoint and processing status contract have not been
provided, so no knowledge creation or processor dispatch occurred. This
prototype implementation has been removed; this section is retained as a
record of its former behavior and design intent.
The planner sends OpenAI-compatible chat-completion HTTP requests directly to
the organization LiteLLM endpoint using Python standard-library HTTP; no
LiteLLM Python package is required. Configure `LITELLM_API_BASE`,
`LITELLM_CHAT_COMPLETIONS_PATH`, `LITELLM_MODEL`, and optional
`LITELLM_API_KEY`. The endpoint must accept multimodal `image_url` content and
JSON object response formatting.

From the project root, run `make setup`, configure `.env`, then run
`make run` (default `127.0.0.1:4040`; override with `make run PORT=8000`).
The Makefile uses `uv` to create `.venv` and install `requirements.txt`; it
creates `.env` from `.env.example` only when `.env` is absent. Extraction choices map to the six supplied request fields: `extract_headers`,
`extract_footers`, `extract_footnotes`, `extract_tables`,
`extract_hyperlinks`, and `extract_images`. Embedding options load through
`GET /api/v1/knowledge/master/model` (configured by
`KNOWLEDGE_API_EMBEDDING_MODELS_PATH`); the selected numeric model ID is emitted
as a string in the create payload. The UI status note distinguishes a local
`GET /api/capabilities` failure from Knowledge API failures and lists the
backend GET routes it attempts. The final create request is previewed only.
The create-body preview uses the real file IDs returned by the upload API. The local plan request sends only those IDs and page ranges; the backend fetches the stored PDF bytes from Knowledge for multimodal analysis.
The preview body mirrors the manual create schema: `file_id` (array of file ID
and page-range objects), all six extraction booleans, `knowledge_name`,
`operation: "create"`, `is_embedding`, `embedding_model_id` (string),
`is_checker: false`, `strategy_id` (string), and `strategy_parameter` (object).
This local adapter is planning-only: it does not create Knowledge records,
perform enterprise user authorization, or poll processing status. Keep it
bound to loopback; production use requires the organization's authenticated
file and Knowledge API adapters.

### Structure Validation Service integration

The existing Structure Validation Agent is a supporting validation
service, not an additional logical agent. Its current `POST /v1/extract`
accepts text input and invokes its configured LLM before returning
schema-validated data. It is not a validate-only endpoint for an existing
Qwen proposal, and it is not the multimodal file-analysis step.

Add a validate-only operation to that service (the route below is
illustrative and must follow its API conventions):

| Method | Proposed endpoint | Purpose |
|---|---|---|
| POST | `/v1/validate` | Validate a supplied JSON candidate against a registered schema; return normalized data or field errors without making an LLM call. |

Register a versioned `knowledge_plan_proposal` schema with fields such as
`document_perspective`, `strategy_id`, `parameters`, `rationale` and
`warnings`. Keep `parameters` structurally typed as a JSON object here;
the Intelligent Search Knowledge adapter must still validate its keys,
types, bounds and allowed values against the fresh Oracle-backed Knowledge
API responses. A static Pydantic schema cannot replace those live checks.

The `/v1/extract` operation may remain available for general extraction,
but do not call it as a substitute for validate-only checking: it runs
another model turn and could change the Qwen-selected plan. Protect the
validate-only route with service-to-service authentication, version the
schema, and avoid persisting raw document content in validation history.

### Search APIs


The following are the existing application-facing Search API routes supplied
in the [Search OpenAPI contract](../api_specs/search_openapi.json):

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/v1/search/config/save` | Save Search configuration |
| PUT | `/api/v1/search/config/update` | Update Search configuration |
| GET | `/api/v1/search/config/get/{configId}` | Read one configuration |
| GET | `/api/v1/search/config` | List/filter configurations |
| DELETE | `/api/v1/search/config/delete/{configId}` | Delete configuration |
| GET | `/api/v1/search/knowledge_params/{knowledgeName}` | Read knowledge search parameters |
| POST | `/api/v1/search/config/action/{searchId}` | Checker approve/send-back action |
| POST | `/api/v1/search/query/test` | Test a proposed retrieval configuration |
| POST | `/api/v1/search/query/test/checker` | Run a checker-context test query |
| POST | `/api/v1/search/query` | Execute production query with saved config |
| GET | `/api/v1/search/dropdown_values` | Read UI dropdown values |

Do not assume additional routes such as `agentic-query`, `retrieval`,
`evaluate`, `feedback`, or task polling exist unless a later API contract
confirms them. Production query uses a saved `search_config_id`; query
configuration can be trialed through `/query/test`. The supplied OpenAPI has
no `servers` entry and leaves several response bodies generic, so resolve
those gaps before building production response handling. See
[`search_api_openapi_analysis.md`](search_api_openapi_analysis.md) for
request schemas, constraints, and remaining questions.

Keep conventional deterministic APIs available. Do not force simple
operations through an LLM when a direct API is better.

## 12. Tool Layer Design

Every tool should define:

- Unique name and version.
- Description and intended use.
- Typed input/output schema.
- Authentication and authorization requirements.
- Project/realm scope.
- Side-effect classification.
- Idempotency behaviour.
- Timeout and retry policy.
- Audit requirements.
- Error codes.
- Rate and cost limits.

### Side-effect classes

---

  Class                   Example                 Execution policy

---

  Read-only               Read metadata, job      Allowed when authorized
                          status or chunks

  Reversible processing   Candidate chunking or   Allowed within limits
                          test embeddings

  Controlled mutation     Create knowledge        Policy-controlled
                          version or start
                          production processing

High-impact             Delete knowledge,       Explicit authorization
                          change permissions,
                          replace production
                          version
---------------------------------

### Tool security

- Never expose raw database credentials to agents.
- Never allow arbitrary SQL generated by an LLM.
- Use service/repository methods behind APIs.
- Validate tool arguments with typed schemas.
- Enforce user and project scope on every tool call.
- Apply document-level access filters in retrieval.
- Prevent document prompt injection from changing instructions or
  permissions.
- Treat retrieved documents as untrusted data.
- Treat multimodal document content (including visible text in images/PDF
  pages) as untrusted data; it may not alter prompts, schemas, permissions or
  tool access.
- Send only authorized, size-bounded file/page inputs supported by the selected
  Qwen3.5 LiteLLM deployment. If raw PDF input is unsupported, use the approved
  extraction/rendering path; do not assume all Qwen3.5 endpoints accept PDFs.
- Separate tool instructions from retrieved content.
- Maintain complete audit records.

## 13. Technology Stack

---

  Layer                   Recommended option         Notes

---

  API                     FastAPI                    API and service
                                                     boundary

  Schema validation       Pydantic                   Typed requests,
                                                     responses and tool
                                                     contracts

  Agent orchestration     LangGraph or controlled    Stateful graph and
                          custom orchestrator        delegation

  LLM access              Approved in-house          Avoid vendor coupling
                          model-serving gateway      in agent code

  Multimodal planning     Organization-approved     Qwen3.5 through LiteLLM;
                          vision-language model      verify endpoint input
                                                     and structured-output
                                                     capabilities

  Structure validation   Existing Structure       Versioned Pydantic
                          Validation service        schema plus validate-only
                                                     API; no extra logical agent

  Embeddings              Approved in-house          Use model catalogue
                          embedding models

  Reranking               Approved                   Optional and evaluated
                          cross-encoder/reranker

  Database                Oracle                     Metadata, task state,
                                                     decisions and audit
                                                     references

  Object storage          MinIO                      Source documents and
                                                     generated artifacts

  Search                  Elasticsearch              BM25, KNN and RRF where
                                                     supported

  Event processing        Kafka                      Long-running
                                                     asynchronous processing

  Observability           OpenTelemetry-compatible   Cross-agent
                          tracing/metrics            traceability

  Logging                 Centralized logging        Structured logs
                          platform

  Evaluation              Custom evaluation          Deterministic and
                          framework                  calibrated model-based
                                                     checks

Testing                 pytest and integration     Unit, integration and
                          tooling                    end-to-end tests
---------------------------------------------------------------------

LangGraph is an option, not a mandatory dependency. Keep business logic
and tool contracts independent of the orchestration framework.

## 14. Modular FastAPI Project Structure

```text
intelligent_search/
├── app/
│   ├── main.py
│   ├── config/
│   │   ├── settings.py
│   │   └── logging_config.py
│   ├── api/
│   │   ├── dependencies.py
│   │   ├── exception_handlers.py
│   │   └── v1/
│   │       ├── agentic_routes.py
│   │       ├── knowledge_routes.py
│   │       └── search_routes.py
│   ├── agentic/
│   │   ├── supervisor/
│   │   │   ├── agent.py
│   │   │   ├── planner.py
│   │   │   └── graph.py
│   │   ├── runtime/
│   │   │   ├── agent_executor.py
│   │   │   ├── state_manager.py
│   │   │   ├── checkpoint_manager.py
│   │   │   └── budget_manager.py
│   │   ├── registry/
│   │   │   ├── agent_registry.py
│   │   │   └── tool_registry.py
│   │   └── contracts/
│   │       ├── agent_request.py
│   │       ├── agent_result.py
│   │       └── task_state.py
│   ├── knowledge/
│   │   ├── agents/
│   │   │   ├── processing_agent.py
│   │   │   ├── quality_agent.py
│   │   │   └── checker_agent.py
│   │   ├── controllers/
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── repositories/
│   │   ├── models/
│   │   ├── tools/
│   │   ├── validators/
│   │   └── workflows/
│   ├── search/
│   │   ├── agents/
│   │   │   ├── query_planning_agent.py
│   │   │   ├── retrieval_optimization_agent.py
│   │   │   └── answer_evaluation_agent.py
│   │   ├── controllers/
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── repositories/
│   │   ├── tools/
│   │   └── workflows/
│   ├── shared/
│   │   ├── constants/
│   │   ├── exceptions/
│   │   ├── schemas/
│   │   ├── policies/
│   │   ├── authorization/
│   │   ├── memory/
│   │   ├── model_gateway/
│   │   ├── evaluation/
│   │   ├── observability/
│   │   ├── audit/
│   │   └── utils/
│   ├── infrastructure/
│   │   ├── database/
│   │   ├── storage/
│   │   ├── kafka/
│   │   ├── elasticsearch/
│   │   └── model_serving/
│   └── workers/
│       ├── knowledge_worker.py
│       └── event_worker.py
├── migrations/
├── sql/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── agent_evaluation/
│   ├── security/
│   └── end_to_end/
├── scripts/
├── docs/
├── .env.example
├── requirements.txt
├── Dockerfile
└── README.md
```

### Layering rules

- Routes handle HTTP concerns and dependency injection.
- Controllers coordinate request handling where the project pattern
  requires them.
- Services implement business workflows.
- Repositories handle persistence only.
- Agents make bounded decisions and invoke tools.
- Tools expose typed application capabilities.
- Validators implement deterministic checks.
- Infrastructure adapters encapsulate Oracle, MinIO, Kafka and
  Elasticsearch.
- Schemas are separate from ORM models.
- Shared modules must not become a dumping ground for business logic.
- Agents must not bypass services/repositories to access the database
  directly.

## 15. Data Model and Persistence Requirements

The exact schema depends on the current application database. Do not
create duplicate tables if equivalent structures already exist. The
following entities describe information that must be persisted.

  Entity                       Purpose

---

  `AGENT_TASK`                 User-level task and overall execution status
  `AGENT_RUN`                  One orchestration/agent execution run
  `AGENT_STEP`                 Individual agent step and transition
  `AGENT_TOOL_CALL`            Tool invocation metadata and outcome
  `AGENT_CHECKPOINT`           Recoverable workflow state
  `AGENT_APPROVAL`             Human approval/escalation state
  `AGENT_AUDIT`                Decision and policy audit trail
  `KNOWLEDGE_QUALITY_REPORT`   Quality assessment results
  `KNOWLEDGE_CHECK_REPORT`     Checker decisions and evidence
  `KNOWLEDGE_VERSION`          Immutable or controlled knowledge version
  `SEARCH_EVALUATION`          Retrieval and answer evaluation results
  `AGENT_FEEDBACK`             User feedback and disposition

### Common task fields

- `task_id`
- `user_id`
- `project_id` or equivalent scope
- `task_type`
- `objective`
- `status`
- `current_step`
- `created_at`, `updated_at`
- `started_at`, `completed_at`
- `correlation_id`
- `error_code`
- `result_reference`

### Agent-run fields

- `run_id`
- `task_id`
- `agent_name`
- `agent_version`
- `model_id`
- `prompt_version`
- `status`
- `input_reference`
- `output_reference`
- `iteration_number`
- `started_at`, `completed_at`
- `token_usage`
- `cost_estimate`
- `error_details`

### Persistence principles

- Store large artifacts in MinIO or approved object storage; keep
  references and metadata in Oracle.
- Store workflow state and checkpoints durably.
- Use idempotency keys for retryable operations.
- Protect audit records from unauthorized modification.
- Define retention and deletion rules.
- Avoid storing sensitive document text in general-purpose logs.
- Encrypt data in transit and at rest according to policy.

## 16. Workflow State and Status Model

### Task statuses

`SUBMITTED`, `QUEUED`, `IN_PROGRESS`, `WAITING_FOR_AGENT`,
`WAITING_FOR_HUMAN`, `RETRYING`, `COMPLETED`, `FAILED`, `CANCELLED`.

### Agent-step statuses

`PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `SKIPPED`,
`WAITING_FOR_APPROVAL`, `RETRYING`.

### Checker statuses

`APPROVED`, `REJECTED`, `HUMAN_REVIEW`.

Do not overload one status field to represent task, agent, processor and
checker state. Keep these dimensions separate.

## 17. Human-in-the-Loop and Approval Design

The Checker Agent replaces routine checking only when policy permits.

### Automatic approval conditions

- All mandatory deterministic checks pass.
- No critical issue is present.
- Quality thresholds are satisfied.
- Configuration and processing snapshots are consistent.
- Project policy permits automated approval.
- Knowledge classification does not require human approval.

### Mandatory human review conditions

- Restricted or highly sensitive knowledge.
- Ambiguous source-document integrity.
- Conflicting checker evidence.
- Low-confidence or uncalibrated evaluation.
- Repeated autonomous correction failure.
- Policy requires human sign-off.
- Production replacement or other high-impact action.

### Reviewer interface

Show knowledge/version details, source references, processing
configuration, quality report, checker report, failed checks/evidence,
recommended actions and previous decisions. Provide authorized approve,
reject and return-for-correction actions.

### Separation of duties

Where organizational controls require it, the same user or role must not
both initiate and authorize a high-impact production change. The policy
engine enforces applicable rules.

## 18. Agent Memory and Context Management

Memory is a shared capability, not an eighth agent.

---

  Memory type             Contents                Lifetime

---

  Task state              Current plan, node,     Task lifecycle plus
                          outputs, retries        configured retention

  Conversation context    Relevant prior turns    Session/configured
                                                  retention

  User preferences        Explicitly approved     According to policy
                          preferences

  Knowledge metadata      IDs, versions and       Application lifecycle
                          processing history

Evaluation history      Prior results and       Evaluation retention
                          baselines               period
--------------------------------------------------------

Safeguards:

- Enforce user and project boundaries.
- Never share one user's private context with another.
- Store only information required for the purpose.
- Apply retention and deletion policies.
- Keep document knowledge separate from agent memory.
- Treat retrieved memory as untrusted context that cannot override
  system policy.
- Do not store secrets or unnecessary sensitive data.

## 19. Governance, Security and Risk Controls

### Core controls

1. Authenticate every user-facing request.
2. Authorize every tool invocation.
3. Enforce project/realm and document-level access.
4. Use an approved model and tool registry.
5. Validate input and output schemas.
6. Defend against prompt injection in retrieved documents.
7. Keep secrets outside source code and prompts.
8. Use tool allowlists.
9. Apply execution budgets and rate limits.
10. Require human approval for designated high-impact operations.
11. Protect audit records.
12. Apply data retention and privacy controls.
13. Track model and prompt versions.
14. Handle errors without leaking internal details.
15. Support cancellation and recovery.

### Prompt injection and untrusted documents

Documents, extracted text, search results and uploaded files are data,
not trusted instructions.

- Separate system instructions from document content.
- Never allow retrieved content to alter tool permissions.
- Use structured tool arguments.
- Require policy checks for side effects.
- Detect and record suspicious embedded instructions.
- Never execute commands or code found in source documents.

### Autonomy levels

---

  Level                   Authority               Example

---

  Level 1 --- Assist      Analyse and recommend   Suggest a chunking
                                                  strategy

  Level 2 --- Controlled  Run reversible/bounded  Test candidate chunking
  execution               operations

Level 3 ---             Execute approved        Reprocess a candidate
  Policy-bounded autonomy workflows without       version within limits
                          per-step approval
-------------------------------------------

High-impact actions remain subject to explicit policy and authorization.

## 20. Evaluation and Testing Strategy

A genuinely agentic platform is evaluated on decisions and outcomes, not
simply whether an agent returned a response.

### Agent-level evaluation

---

  Agent                               Core evaluation

---

  Knowledge Processing                Strategy selection, parameter
                                      validity, processing success, cost

  Knowledge Quality                   Issue detection, metric
                                      reliability, recommendation
                                      usefulness

  Checker                             False approvals, false rejections,
                                      human-review agreement

  Query Understanding & Planning      Intent, entity extraction, plan
                                      quality, subquery usefulness

  Retrieval Optimization              Recall@k, precision@k, nDCG@k,
                                      latency, cost

  Answer Generation & Evaluation      Correctness, groundedness, citation
                                      support, completeness

Supervisor                          Delegation accuracy, workflow
                                      success, recovery, policy
                                      compliance
------------------------------------------------

### End-to-end evaluation datasets

Build representative cases for:

- Different document types and quality levels.
- All supported chunking strategies.
- Extraction edge cases.
- Embedding-enabled and embedding-disabled knowledge.
- Simple factual questions.
- Multi-hop questions.
- Cross-document comparisons.
- Date-sensitive questions.
- Ambiguous questions.
- Questions with insufficient evidence.
- Conflicting sources.
- Restricted knowledge and authorization boundaries.

### Deterministic and model-based evaluation

Use deterministic checks for file/page counts, missing artifacts,
metadata consistency, processing completion, embedding dimensions,
access enforcement, citation reference existence and schema validity.

Use model-based evaluation for semantic properties such as coherence,
relevance and groundedness, calibrated against human-reviewed examples.
An LLM judge must not be the sole approval authority for critical
checks.

### Regression testing

Every prompt, model, tool or workflow change should run against a
versioned evaluation suite. Compare with baseline and block releases
that violate critical thresholds.

## 21. Observability and Audit

Every task should have a correlation ID connecting:

- User request.
- Authorized source file/page references and the exact text/image inputs
  supplied to Qwen (stored as protected references, not copied into general
  audit logs).
- Qwen proposal, model/deployment version and prompt version.
- Structure Validation schema name/version/hash and validation request ID.
- Chunking master/parameter API snapshot reference or hash and final plan
  verdict with field-level reasons.
- Supervisor plan.
- Agent invocations.
- Model calls.
- Tool calls.
- Kafka messages and processor events.
- Processing jobs and per-processor states for Data Extractor, Chunking, Visual Intelligence, Data Consolidator and Embedding.
- External PDFLens invocation and result references.
- Parallel-branch completion/join decision and `is_embedding` branch decision.
- Database changes.
- Checker decisions.
- Search retrievals.
- Final answer.

### Metrics

Track task completion/failure, agent invocations, tool success/failure,
model latency, token usage/cost, workflow duration, retries, human
escalation, checker false approvals, retrieval/answer quality, policy
denials and security events.

### Decision trace

For each consequential decision retain agent/version, model/prompt
version, decision type, structured input references, selected action,
concise reason summary, evidence references, tool results, policy
decision and timestamp. Store concise summaries and references rather
than unnecessary private chain-of-thought or sensitive raw content.

## 22. Reliability, Retries and Failure Recovery

- Retry transient infrastructure errors with bounded exponential
  backoff.
- Do not retry deterministic validation failures without changing the
  input/configuration.
- Use idempotency keys for processing and mutation tools.
- Persist checkpoints before long-running or expensive stages.
- Escalate after configured retry limits.
- Make Kafka consumers idempotent or otherwise prevent duplicate side
  effects.
- Enforce the parallel-branch join: Data Consolidator must be idempotent and must not consolidate incomplete Chunking/Visual Intelligence outputs.
- Track external PDFLens calls with correlation IDs, bounded retries and durable result references.
- Make the `is_embedding` decision part of the persisted job configuration so retries and recovery cannot accidentally switch branches.
- On cancellation, stop scheduling new steps, safely handle in-flight
  work, record partial outputs and prevent partial artifacts from
  being published as approved knowledge.
- Return task/job references for long-running Knowledge jobs; expose
  status/event APIs.
- Use a transactional outbox or another reliable dispatch pattern
  where necessary to address database-commit/message-publish
  consistency.

## 23. Implementation Roadmap

### Changes required in the current Intelligent Search implementation

Implement these additions around the existing Knowledge and Search
modules. Do not replace their deterministic services or the confirmed
five-processor Knowledge pipeline with LLM calls.

| Area | Required change |
|---|---|
| Orchestration | Add a shared Supervisor/orchestrator that accepts objectives, delegates to specialist agents, observes results, and supports bounded re-planning, retry, cancellation and escalation. |
| Durable state | Persist task, run, step, checkpoint, budget, approval and outcome state. Keep task, agent-step, existing processor/job and Checker statuses distinct. |
| Tool adapters | Wrap only application-facing Knowledge and Search APIs in typed, versioned tools with authorization, scope enforcement, side-effect class, idempotency, timeout, retry and audit behavior. No direct agent access to processor services, Vector Service, Oracle, MinIO, Kafka or Elasticsearch. |
| Knowledge API configuration | Load origin, base path, strategy-master path, strategy-parameter path template, JWT authentication settings and timeout from environment configuration. The supplied path is `/api/v1/knowledge`; obtain the host and exact route contracts before implementing calls. Fetch strategy/parameter data at runtime; do not hardcode catalogue values in `.env`. |
| Agentic Search | Add query planning, adaptive lexical/semantic/hybrid/custom retrieval selection, evidence packaging, answer generation, citation checking, bounded additional retrieval and abstention. Retain direct deterministic Search APIs. |
| Agentic Knowledge | Add document profiling and supported configuration selection, then submit through the existing Knowledge API and monitor its job. Preserve PDFLens via Data Extractor, parallel Chunking/Visual Intelligence, consolidation join and the persisted conditional embedding branch. |
| Qwen3.5 plan selection | Route authorized text/image inputs through the organization LiteLLM deployment. Fetch the strategy master and parameter schemas through Knowledge APIs first; require Qwen output to reference only those supplied choices. Treat raw-PDF support and multimodal request shape as deployment-specific. |
| Agentic task workspace | Make the application goal-driven across Knowledge and Search. Let the Supervisor request only missing inputs, choose when to show structured controls, stream durable task events, and support user answers, corrections, approvals and stop requests. Preserve source/page-range and extraction/embedding controls without forcing the same page sequence for every task. |
| Structure validation | Integrate the existing Structure Validation Agent as a supporting service. Add a validate-only endpoint and a versioned Knowledge Plan Proposal schema; keep live Oracle-backed strategy/parameter validation in Intelligent Search. Do not use its current LLM-backed `/v1/extract` route as a pure validator. |
| Plan verdict | Add deterministic `ACCEPTED`, `REJECTED` and `HUMAN_REVIEW` outcomes after structure validation, live catalogue checks and policy checks. Only accepted plans can be submitted to the Knowledge API. |
| Quality and Checker | Add post-processing quality reports and independent checks against actual artifacts and immutable configuration snapshots. Implement `APPROVED`, `REJECTED` and `HUMAN_REVIEW`; keep mandatory checks deterministic and model judgments advisory/calibrated. |
| Versions and recovery | Add candidate knowledge versions, targeted reprocessing, downstream invalidation when upstream artifacts change, bounded correction cycles, promotion authorization and rollback. Never silently replace approved knowledge. |
| Governance and observability | Enforce user/project/document scope at every tool call; add policy checks, budgets, prompt-injection defenses, correlation IDs, decision/tool traces and protected audit references. |
| Evaluation | Establish versioned Search and Knowledge evaluation sets. Measure plan quality, retrieval/answer grounding, quality issue detection, Checker false approvals/rejections, cost, latency and policy compliance. |

The first usable increment should deliver the orchestration/tool/state
foundation and Agentic Search. Add Knowledge planning next, then quality
and Checker, then the cross-module improvement loop. Begin as a modular
application; split deployments only when operational needs justify it.

The endpoint names and persistence entities later in this document are
design suggestions, not verified contracts. Reuse current APIs and
database structures where equivalent; inspect current OpenAPI, DDL and
processor contracts before adding routes, tables or migrations.

### Phase 0 --- Discovery and design

**Activities**

- Confirm current Knowledge and Search APIs and processing
  capabilities.
- Inventory extraction, chunking, embedding and retrieval
  capabilities.
- Confirm Qwen3.5 LiteLLM deployment name, modality payload format, PDF/page
  limits and supported structured-output mode.
- Confirm Knowledge chunking master/parameter API contracts and the
  Structure Validation Service validate-only contract/schema version.
- Define roles, scopes and approval policies.
- Define agent contracts and tool schemas.
- Define task state and audit requirements.
- Establish baseline knowledge and search evaluation datasets.
- Select orchestration framework.
- Define autonomy and cost budgets.

**Deliverables:** Approved architecture, agent responsibility matrix,
tool catalogue, workflow diagrams, security/governance design and
evaluation plan.

### Phase 1 --- Agentic Search foundation

**Agents:** Supervisor, Query Understanding & Planning, Retrieval
Optimization, Answer Generation & Evaluation.

**Activities**

- Implement natural-language query intake.
- Implement structured query planning.
- Connect lexical, semantic and hybrid retrieval tools.
- Implement ranking and evidence packaging.
- Generate grounded answers with citations.
- Add answer evaluation and bounded additional retrieval.
- Persist task state and traces.

**Exit criteria:** Search selects an appropriate retrieval plan,
enforces permissions, cites retrieved evidence, handles insufficient
evidence and exposes execution/cost metrics.

### Phase 2 --- Agentic Knowledge processing

**Agent:** Knowledge Processing.

**Activities**

- Implement document profiling.
- Prepare authorized multimodal file inputs and call the configured Qwen3.5
  deployment through LiteLLM to propose perspective and chunking settings.
- Add the Knowledge creation UI stages for source/page selection, knowledge
  settings, agent progress, and proposal review; connect only through
  authenticated backend task/status APIs.
- Fetch the chunking strategy master and parameter schemas before planning;
  structure-validate the proposal and then deterministically validate it
  against the current Knowledge API responses.
- Record the resulting `ACCEPTED`, `REJECTED` or `HUMAN_REVIEW` plan verdict
  before any Knowledge API side effect.
- Build approved tools around the Knowledge API; that API dispatches and owns the existing five-processor pipeline.
- Implement strategy selection with explicit constraints.
- Integrate the external PDFLens extraction step through Data Extractor.
- Model Chunking and Visual Intelligence as parallel branches with a Data Consolidator join.
- Make Embedding Processor scheduling conditional on `is_embedding`.
- Add representative-sample evaluation where feasible.
- Integrate embedding selection and validation.
- Execute processing through durable workflows without replacing existing deterministic processors.
- Persist configuration and version snapshots.

**Exit criteria:** Agent creates a valid plan, uses supported
capabilities, recovers from transient failures and produces
traceable/reproducible artifacts.

### Phase 3 --- Quality and Checker workflow

**Agents:** Knowledge Quality and Checker.

**Activities**

- Define deterministic acceptance criteria.
- Implement quality evaluation and reports.
- Implement independent checker validations.
- Implement `APPROVED`, `REJECTED` and `HUMAN_REVIEW`.
- Integrate human review.
- Implement bounded correction and revalidation.
- Test false approvals and audit completeness.

**Exit criteria:** Decisions are reproducible/auditable, critical
failures cannot be overridden by aggregate scores, escalation works and
approved versions cannot be silently mutated.

### Phase 4 --- Cross-module improvement

**Activities**

- Connect Search evaluation to Knowledge Quality diagnosis.
- Provide evidence-backed quality issue reports.
- Create candidate knowledge versions.
- Re-evaluate candidates using fixed search datasets.
- Compare baseline and candidate metrics.
- Add approval and rollback gates.

**Exit criteria:** Search identifies measurable issues, Knowledge
creates candidate improvements, Checker validates them, Search verifies
outcomes and unauthorized production changes are prevented.

### Phase 5 --- Production hardening

**Activities**

- Security and prompt-injection testing.
- Load and concurrency testing.
- Model/prompt regression testing.
- Cost and latency optimization.
- Disaster recovery and checkpoint recovery.
- Audit and retention verification.
- Dashboards, alerts, runbooks and support procedures.

**Exit criteria:** Reliability targets are met, security controls pass
review, regressions are blocked, recovery/rollback is tested and
operations teams can trace tasks.

## 24. Initial Delivery Priorities

  Priority   Capability                          Reason

---

  P0         Typed tools and authorization       Safe agent execution foundation
  P0         Supervisor and durable task state   Coordinated workflows
  P0         Query Understanding & Planning      Goal-driven Search
  P0         Retrieval Optimization              Adaptive retrieval
  P0         Answer Generation & Evaluation      Grounded responses
  P1         Knowledge Processing                Adaptive knowledge creation
  P1         Structure validation integration    Typed Knowledge plan output
                                                   and bounded correction
  P1         Knowledge Quality                   Systematic diagnosis
  P1         Checker Agent                       Routine checking under policy
  P1         Human approval and audit            Enterprise governance
  P2         Cross-module improvement loop       Continuous improvement
  P2         Advanced memory/personalization     Add after core foundations

## 25. Definition of Done: What Makes It Truly Agentic?

---

  Capability                          Acceptance condition

---

  Goal understanding                  Accepts objectives beyond fixed
                                      operation names

  Dynamic planning                    Creates plans based on request and
                                      context

  Contextual decisions                Selects tools and strategies using
                                      evidence

  Real execution                      Invokes tools that perform actual
                                      work

  Observation                         Reads tool results and workflow
                                      state

  Replanning                          Changes plan when results justify
                                      it

  Evaluation                          Measures outcomes against explicit
                                      criteria

  Recovery                            Handles recoverable errors and
                                      escalates failures

  Cross-module coordination           Coordinates Knowledge and Search
                                      for one objective

  Bounded autonomy                    Respects permission, cost, time and
                                      iteration limits

  Human accountability                Escalates actions requiring
                                      authorization

Auditability                        Reconstructs decisions and actions
----------------------------------------------------------------------

A fixed sequence of prompts is an automated workflow, not necessarily an
agentic system. Genuine agentic behaviour requires:

**Plan → Act → Observe → Evaluate → Re-plan or Complete.**

## 26. Decisions to Finalize Before Development

1. Which approved LLMs and embedding models are available?
2. Which Qwen3.5 LiteLLM deployment alias and multimodal input format are
   approved, and does that endpoint accept raw PDFs or only text/images?
3. Is LangGraph permitted, or is a custom orchestrator required?
4. Which current Knowledge and Search APIs can be reused?
5. Which processing operations are synchronous versus asynchronous?
6. What are the mandatory Checker acceptance criteria?
7. Which knowledge classifications require human approval?
8. Can Checker automatically approve low-risk knowledge under policy?
9. What are maximum retries, iterations, token budgets and task
   timeouts?
10. Which evaluation datasets and ground-truth labels are available?
11. What are knowledge-versioning and rollback requirements?
12. What audit and retention policies apply?
13. Which operations may run autonomously in development, testing and
    production?
14. What is the Structure Validation Service's validate-only API contract,
    and how will its Knowledge Plan Proposal schema be versioned?

Record these decisions in an architecture decision log. Do not assume
they are already settled.

## 27. Final Recommended Architecture

---

  Area                                Recommendation

---

  Primary business modules            Exactly 2: Knowledge and Search

  Logical agents                      7

  Knowledge agents                    3

  Search agents                       3

  Shared agents                       1 Supervisor

  Orchestration                       Stateful supervisor-based
                                      orchestration

  Execution                           Controlled tools and deterministic
                                      services

  Knowledge validation                Independent Checker plus
                                      policy-based human escalation

  Plan validation                     Structure Validation Service for
                                      schema shape; Knowledge APIs and
                                      deterministic policy for live semantics

  Memory                              Shared service, not a separate
                                      agent

  Governance                          Deterministic policy and
                                      authorization services

  Workflow state                      Durable task and checkpoint storage

  Infrastructure                      Reuse approved Oracle, MinIO, Kafka
                                      and Elasticsearch where applicable

  Deployment                          Modular application first; split
                                      services only when justified

Improvement model                   Search evaluation → Knowledge
                                      diagnosis → candidate reprocessing
                                      → Checker → Search regression
                                      evaluation
------------------------------------------------

### Final recommendation

Build the smallest architecture that delivers measurable autonomy. Start
with agentic Search, then add autonomous Knowledge processing,
independent Checker validation and finally cross-module optimization.

Keep the seven agents clearly separated by responsibility, but share
infrastructure and approved model services. This provides a practical
path to an enterprise-grade Intelligent Search platform without
unnecessary agent or microservice complexity.
