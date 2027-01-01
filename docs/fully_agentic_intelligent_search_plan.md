# Fully Agentic Intelligent Search (Agentic IS) — Complete Master Plan

**Document Status:** Master Architecture & Implementation Plan  
**Baseline Inputs:**
- [`agentic_is_business_requirements.md`](agentic_is_business_requirements.md) (C-01–C-07, BR-01–BR-18, hard RAG challenges, NFRs, rollout & metrics)
- [`phase_1_current_platform_analysis.md`](phase_1_current_platform_analysis.md) (current Knowledge/Search platform & five-processor pipeline)
- [`phase_2_common_agentic_foundation.md`](phase_2_common_agentic_foundation.md) (existing `intelligent_search/core` & SQLAlchemy ORM foundation)
- [`knowledge_api_openapi_analysis.md`](knowledge_api_openapi_analysis.md), [`knowledge_template_api_analysis.md`](knowledge_template_api_analysis.md), [`search_api_openapi_analysis.md`](search_api_openapi_analysis.md)

---

## 1. Vision: Completely Agentic & Mostly Non-Deterministic

Traditional Intelligent Search (IS) is a **deterministic, user-stepped wizard**: users manually upload files, pick chunking strategies and parameters, track background jobs, approve chunks separately, select a saved search configuration, run a single-shot query, and manually piece together answers from snippets.

Simply inserting an LLM into one step of a fixed pipeline only creates an *AI-assisted workflow*, not an agentic system.

**This plan transforms Intelligent Search into a completely agentic, mostly non-deterministic application across every layer**—interaction, planning, orchestration, document intelligence, quality validation, multi-hop retrieval, answer synthesis, cross-module diagnosis, and self-healing:

| Layer | Non-Agentic IS (Current) | Fully Agentic IS (Target) |
|---|---|---|
| **User Experience** | Fixed multi-page forms & wizards | **Interactive, goal-driven workspace**; two-way conversational co-pilot that surfaces contextual controls, clarifying questions, editable diffs, evidence, and human approval gates right when needed |
| **Control Flow** | Hardcoded sequential steps | **Non-deterministic cognitive loop** (`Observe → Reason → Plan → Act → Reflect → Re-plan`) with interactive human-in-the-loop checkpoints; no static step graph |
| **Knowledge Setup** | Manual selection of strategy, params, extraction flags, embeddings | Multimodal reasoning over actual documents + live catalogues; interactive plan review, human-approved creation, template compatibility checks, and feedback-driven recovery |
| **Validation & Approval** | Manual/disconnected chunk review | Agentic artifact quality assessment paired with **mandatory human-in-the-loop Checker approval**—agent evaluates and recommends, human approves/rejects/remarks before chunk approval API calls |
| **Search & Retrieval** | Single-shot query against user-picked config | Dynamic query decomposition, multi-hop iterative retrieval, interactive user steering/clarification, adaptive filter/strategy refinement, evidence-coverage evaluation |
| **Answer & Diagnosis** | Raw snippet list; "no results" gives no reason | Grounded synthesis with provenance, conflict/freshness detection, interactive follow-ups & user feedback loop, abstention when unsupported, and cross-module diagnosis (*"no answer"* vs *"not indexed / under review / failed"*) |

### The Thin Deterministic Shell (Non-Negotiable Enterprise Guardrails)

"Mostly non-deterministic" means **all reasoning, planning, routing, tool selection, refinement, and evaluation are non-deterministic**, while a **thin deterministic governance shell** enforces enterprise safety, security, and platform invariants:

1. **API-Only Tool Boundary:** Agents reason freely, but execute *only* through typed, application-facing Knowledge and Search APIs. Agents never call Kafka, the five processors, Oracle, MinIO, Elasticsearch, PDFLens, or Vector Service directly.
2. **Deterministic Auth & Scope:** Bearer JWTs remain strictly server-side; user, realm, and project permissions are enforced deterministically at every backend/API call before any content enters model context.
3. **Deterministic Schema & Catalogue Validation:** Model proposals are never trusted blindly—every Knowledge create payload, template, or Search request is validated against live API catalogues, actual PDF page counts, and typed Pydantic schemas.
4. **Human-in-the-Loop (HITL) Governance & Feedback:** Consequential mutations (`POST /knowledge/create`, template writes, Search config saves/updates, job retries/reprocessing, and **especially Checker chunk approvals**) require explicit human approval. Human edits, rejections, and remarks are captured as structured feedback that drives agent re-planning.
5. **Bounded Autonomy & Durable State:** Every non-deterministic loop is constrained by explicit budgets (max iterations, tool calls, elapsed time, tokens, cost) and persisted via **SQLAlchemy ORM** (no handwritten SQL) so tasks can pause, resume across restarts, and be audited.
6. **Direct HTTP Model Gateway:** All LLM/multimodal calls go to the organization-hosted LiteLLM endpoint over HTTP (no LiteLLM Python SDK installed; no credentials exposed to browser or prompts).

---

## 2. Architecture Overview

### 2.1 High-Level System Architecture

```mermaid
graph TB
    User("User: Natural Language Goal / Decisions") --- UI["Adaptive Agentic Workspace UI"]
    UI --- API["Agentic IS FastAPI Backend & SSE/WebSocket Event Stream"]

    subgraph CognitiveLayer ["Non-Deterministic Cognitive Layer (Agents)"]
        SUP["Supervisor Agent - Dynamic Planner, Router & Reflector"]
        KPA["Knowledge Processing Agent - Multimodal Profiling & Config Reasoning"]
        KVA["Knowledge Validation & Checker Agent - Artifact Quality & Chunk Approval"]
        QUP["Query Understanding & Planning Agent - Intent, Scope & Multi-Hop Decomposition"]
        ROA["Retrieval Optimization Agent - Iterative Search & Coverage Loop"]
        AGE["Answer Generation & Evaluation Agent - Grounded Synthesis, Conflict & Faithfulness"]

        SUP --- KPA
        SUP --- KVA
        SUP --- QUP
        SUP --- ROA
        SUP --- AGE
    end

    API --- SUP

    subgraph GovernanceShell ["Thin Deterministic Governance & Runtime Shell"]
        AUTH["Auth & Realm Scope Enforcer"]
        BUDGET["Budget, Retry & Circuit-Breaker Controller"]
        VALID["Catalogue, Schema & Policy Validator"]
        TOOLREG["Typed Allow-Listed Tool Registry & Audit Sink"]
        STATE[("Durable Task & Event Store - SQLAlchemy ORM")]
        LLM["Org LiteLLM HTTP Client - Text & Multimodal Qwen3.5"]
    end

    SUP --- TOOLREG
    SUP --- LLM
    SUP --- STATE

    subgraph PlatformAPIs ["Existing Application-Facing Platform APIs (Unchanged Ownership)"]
        KAPI["Knowledge API - /api/v1/knowledge/*"]
        SAPI["Search API - /api/v1/search/*"]
    end

    TOOLREG -->|"Server-side JWT"| KAPI
    TOOLREG -->|"Server-side JWT"| SAPI

    subgraph InternalInfra ["Internal Platform Infrastructure (Outside Agent Boundary)"]
        KAPI --> PIPE["5 Kafka Processors: Data Extractor to Chunking + Visual Intel to Consolidator to Embedding"]
        PIPE --> KSTORE["PDFLens, MinIO, Oracle"]
        SAPI --> SSTORE["Vector Service, Elasticsearch - BM25 / KNN / RRF / Custom"]
    end
```

### 2.2 The Core Non-Deterministic Execution Loop

Every user task—whether Knowledge creation, Search, troubleshooting, or a hybrid goal spanning both—runs through a single **durable cognitive loop** owned by the Supervisor Agent:

```text
1. OBSERVE  — Read user goal/reply, durable task state, prior evidence, active jobs, permissions, and remaining budget.
2. REASON   — Assess what is known, what is missing, what failed, and whether the goal is satisfied.
3. PLAN     — Dynamically decide the next best action(s):
                • Ask the user a targeted clarifying question (with optional structured UI controls)
                • Delegate a sub-goal to one or more specialist agents (sequentially or in parallel)
                • Invoke an authorized read/write Knowledge or Search API tool
                • Request user/policy approval before a consequential side effect
                • Pause to monitor an asynchronous Knowledge job
                • Pivot modules (e.g., from Search failure -> Knowledge lifecycle diagnosis)
                • Synthesize final outcome, qualify uncertainty, or abstain
4. ACT      — Execute through the deterministic Governance Shell (auth check -> schema check -> budget check -> tool/agent call -> audit log).
5. REFLECT  — Inspect real tool/agent outputs (never assume success from model confidence alone).
6. RE-PLAN  — Update the living plan in durable state and loop until goal achieved, user stops, or escalation/budget limit is reached.
```

---

## 3. Agent Roster & Non-Deterministic Responsibilities

The system uses **six collaborating cognitive agents** built on the shared `intelligent_search/core` protocol. Rather than following a rigid baton-pass, the Supervisor dynamically composes them based on runtime observations.

### 3.1 Supervisor Agent (Dynamic Orchestrator & Task Owner)
- **Role:** Owns the end-to-end user task across both Knowledge and Search modules.
- **Non-Deterministic Decisions:**
  - Interprets open-ended user goals (e.g., *"Index these contracts and tell me which ones have auto-renewal clauses"*).
  - Decides when information is missing and generates minimal, context-specific clarification prompts (BR-02).
  - Dynamically sequences or re-orders specialist agents based on intermediate results.
  - Monitors long-running Knowledge jobs (`GET /api/v1/knowledge/fetchJob`, `fetchFileTaskStatus`, `GET /api/v1/knowledge/get`) using string `status_id` values (`in_progress`, `failed`, etc.) and decides whether to wait, explain progress, diagnose a failure, trigger a policy-approved retry, or escalate (BR-06, BR-07).
  - **Cross-Module Diagnosis:** When Search yields no results or user asks *"Why can't I find X?"*, dynamically checks upload status, job stage status, chunk approval status (`under_review`), and activation state (`is_active`) to distinguish *"no evidence found"* from *"not indexed / pending approval / failed"* (BR-17).
- **Guardrails:** Never fabricates API outcomes; never declares knowledge searchable until `GET /api/v1/knowledge/get` confirms `status == "active"` and `is_active == true` (BR-08, BR-09).

### 3.2 Knowledge Processing Agent (Multimodal Ingestion Intelligence)
- **Role:** Turns raw user goals + uploaded documents into optimal, catalogue-valid Knowledge creation plans and manages reusable templates.
- **Non-Deterministic Decisions:**
  - Downloads stored PDFs (`GET /api/v1/knowledge/files/download/{fileId}`) and inspects text, layout, tables, charts, footnotes, headers/footers, and page images via the organization's multimodal LLM (Qwen3.5 over LiteLLM HTTP).
  - Reads live master catalogues (`GET /master/strategy`, `/master/strategyParam`, `/master/model`) and reasons about which extraction flags, chunking strategy, parameters, and embedding model best fit the document's structure and the user's downstream search goal (C-02, BR-03).
  - When a user selects a template (`GET /template`, `GET /template/{templateId}`), treats it as an explicit user constraint, checks compatibility against live catalogues and document characteristics, and explains any conflicts or recommended adjustments without silently overriding user choices (BR-14).
  - Diagnoses failed ingestion jobs and proposes corrective configuration adjustments for bounded reprocessing.
- **Guardrails:** Deterministic validation checks page counts (`1 <= start_page <= end_page <= actual_pages`), live catalogue membership, conditional `is_embedding -> embedding_model_id` rules, and schema compliance before showing the preview for user authorization (BR-04, BR-05). Never saves/modifies/deletes templates without explicit user intent.

### 3.3 Knowledge Validation & Checker Agent (Human-Approved Quality Review)
- **Role:** Evaluates real processing artifacts, prepares evidence-backed quality assessments, and facilitates **mandatory human-approved** chunk validation to transition knowledge from `under_review` to `approved` and `active`.
- **Non-Deterministic Decisions:**
  - Inspects actual extracted/chunked/visual artifacts (`GET /api/v1/knowledge/{knowledgeId}/chunks`, chunk versions, job file statuses) against explicit quality criteria (chunk coherence, table/chart preservation, footnote integrity, truncation, noise).
  - Highlights flagged/risky chunks first, summarizes overall ingestion quality, and drafts recommended per-chunk decisions and remarks (C-04).
  - Engages the human reviewer interactively: answers reviewer questions about specific chunks, explains why a chunk was flagged, and accepts human overrides, batch approvals, selective rejections, or custom remarks.
  - Feeds human rejection remarks and systematic defects (e.g., *"tables are split across chunks"*) directly back to the Supervisor and Knowledge Processing Agent to propose an improved reprocessing configuration.
- **Guardrails:** **Human approval is mandatory before executing `PUT /api/v1/knowledge/{knowledgeId}/chunks`.** The Checker Agent never unilaterally finalizes chunk approval without human sign-off. Tracks 100% chunk coverage because the whole knowledge stays `under_review` until **every chunk** is approved (BR-08), after which the Supervisor monitors embedding (if enabled) and confirms `status == "active"` via `/knowledge/get`.

### 3.4 Query Understanding & Planning Agent (Semantic Intent & Scope Strategist)
- **Role:** Translates natural-language questions into structured, permission-scoped, adaptive retrieval plans.
- **Non-Deterministic Decisions:**
  - Analyzes intent, entities, temporal constraints (*"as of Q1 2025"* vs *"current"*), comparisons, multi-hop dependencies, corpus-wide aggregation intent, and numerical calculation needs.
  - Discovers eligible, active knowledge (`GET /api/v1/knowledge/get` where `is_active: true`) and authorized saved Search configurations (`GET /api/v1/search/config`, `GET /api/v1/search/knowledge_params/{knowledgeName}`) within the user's realm/project scope (C-05, BR-09).
  - Decomposes complex questions into dependency-ordered subquestions / evidence-chain hops (BR-15).
  - Detects ambiguity (multiple matching knowledge bases, unclear date/scope) and prompts the Supervisor to ask a targeted clarifying question rather than guessing (BR-02).
  - Recognizes when a question requires corpus-wide analytics or deterministic numeric calculation beyond passage retrieval and flags scope boundaries early.
- **Guardrails:** Operates strictly within authenticated user/realm scope; never invents unsupported Search API filters or fields.

### 3.5 Retrieval Optimization Agent (Iterative Evidence Hunter)
- **Role:** Executes bounded, adaptive retrieval loops against the Search API until sufficient evidence is gathered or budget is exhausted.
- **Non-Deterministic Decisions:**
  - Selects the best authorized Search configuration (`POST /api/v1/search/query`) or bounded test query (`POST /api/v1/search/query/test` where permitted) and runtime `filter_field_values`.
  - After *every* search call, inspects returned results, match scores, provenance (`doc_id`, `chunk_id`, page/section metadata), and coverage against the subquestions.
  - Dynamically formulates follow-up queries to chase missing hops (e.g., found base policy referencing "Appendix B" -> issues targeted follow-up search for "Appendix B"), broaden overly narrow filters, or inspect adjacent context (C-06, BR-10, BR-15).
  - Stops early when evidence is complete, or escalates/reports gaps when additional queries yield diminishing returns.
- **Guardrails:** Calls only Search APIs (never Elasticsearch/Vector Service directly); enforces strict iteration, tool-call, and latency budgets; never passes unrestricted LLM-invented `custom_query` DSL.

### 3.6 Answer Generation & Evaluation Agent (Grounded Synthesis & Self-Critique)
- **Role:** Synthesizes traceable answers from retrieved evidence and critically audits its own output before returning to the user.
- **Non-Deterministic Decisions:**
  - Assembles multi-hop evidence chains into clear, structured responses with inline source provenance (document, page, section, chunk references) (C-07, BR-11, BR-18).
  - Actively checks for **conflicting or superseded guidance** across retrieved sources (e.g., policy vs FAQ, older vs newer edition). Applies explicit authority/date rules when metadata supports them; otherwise surfaces the conflict transparently and asks or abstains (BR-16).
  - Performs **self-evaluation** (faithfulness, citation coverage, completeness against all subquestions). If a fillable gap is detected and budget remains, requests a targeted re-retrieval loop from the Supervisor/Retrieval Agent instead of hallucinating.
  - Explicitly states the searched knowledge scope and freshness window, and abstains cleanly when evidence is absent (BR-17).
- **Guardrails:** Cannot cite any provenance not returned by Search APIs; never presents a few retrieved passages as exhaustive corpus-wide aggregates.

---

## 4. Mapping All Business Requirements & Hard RAG Challenges

### 4.1 Conversion Use Cases (C-01 to C-07) & Functional Requirements (BR-01 to BR-18)

| Requirement / Use Case | How Fully Agentic IS Satisfies It |
|---|---|
| **C-01, BR-01, BR-02** (Goal-driven + adaptive clarification) | Supervisor accepts natural-language goals, computes missing required inputs dynamically, asks contextual questions in the same durable task, and resumes seamlessly. |
| **C-02, BR-03, BR-04** (Multimodal Knowledge planning + constrained create) | Knowledge Processing Agent profiles PDFs with Qwen3.5 + live master catalogues, explains rationale, validates deterministically against live schemas/page counts, and preserves explicit user choices. |
| **BR-05, BR-12** (Controlled side effects + user control) | Typed allow-listed tools with backend grants; user reviews/edits proposals, authorizes writes/approvals, and can pause or cancel any task at any time. |
| **C-03, BR-06, BR-07** (Durable tracking + accurate lifecycle) | SQLAlchemy ORM task & event store persists `knowledge_id`, `job_id`, plan, decisions, budgets, and correlation IDs; Supervisor polls `fetchJob` using string `status_id` labels and reconciles after restart. |
| **C-04, BR-08** (All-chunks approval) | Knowledge Validation Agent evaluates real chunks and presents interactive review recommendations; **only after human approval** are per-chunk decisions submitted via `PUT /api/v1/knowledge/{knowledgeId}/chunks`, tracking 100% chunk coverage before verifying `status == "active"` via `/knowledge/get`. |
| **C-05, BR-09** (Search eligibility & access scope) | Query Planning discovers only `is_active: true` knowledge and authorized saved Search configs within the authenticated user's realm/project scope. |
| **C-06, BR-10, BR-15** (Adaptive multi-hop retrieval) | Retrieval Optimization Agent iteratively runs bounded subqueries, tracks per-subquestion evidence coverage, and surfaces any unresolved hops. |
| **C-07, BR-11, BR-18** (Grounded answers & provenance) | Answer Agent synthesizes only retrieved evidence, attaches returned source identifiers/pages/sections, and qualifies or abstains when unsupported. |
| **BR-13** (Unified task visibility) | Adaptive workspace UI streams live plan, agent reasoning summaries, progress, questions, decisions, blockers, and final evidence for one unified task. |
| **BR-14** (Template reuse) | Knowledge Processing Agent loads user-selected templates, treats them as constraints, revalidates against live catalogues, and merges with current files/`knowledge_name`. |
| **BR-16** (Conflict & time handling) | Answer & Query Planning agents inspect version/date/approval metadata when available, apply explicit authority policies, or highlight conflicts and abstain. |
| **BR-17** (Scope-aware answers & diagnosis) | Supervisor + Answer Agent state selected scope/time window and cross-check upload/job/approval/active state to distinguish *"no evidence"* from *"not indexed / under review / failed"*. |

### 4.2 Addressing the 11 Real-World Enterprise RAG Challenges

1. **Cross-document, multi-hop questions:** Dynamic decomposition in Query Planning + iterative hop-chasing in Retrieval Optimization + per-hop evidence coverage tracking.
2. **Corpus-wide synthesis & trends:** Query Planning detects global/trend intent; routes to aggregation/scoped summarization when supported, and explicitly labels sample scope (never claiming exhaustive coverage from top-k passages).
3. **Find, inspect, compare, then answer:** Retrieval Agent iterates across search and chunk/document-inspection tools to compare versions side-by-side with provenance.
4. **Conflicting or superseded guidance:** Answer Agent compares authority/version/effective-date metadata, applies governed precedence rules if defined, otherwise presents both sources and abstains from guessing.
5. **As-of-date & changing knowledge:** Query Planning extracts temporal intent; Retrieval applies date filters and reports source/index freshness.
6. **Permission-aware answers across realms/teams:** Query-time identity and realm enforcement in the deterministic backend/API layer before any snippet enters LLM context or logs.
7. **Tables, charts, diagrams & scanned PDFs:** Multimodal Qwen3.5 profiling during ingestion (`extract_tables`, `extract_images`, `extract_footnotes`) + preserving visual/page provenance for user verification.
8. **Numbers & aggregate questions:** Detect calculation intent; route to deterministic calculation/structured APIs if available, otherwise state sample limitations explicitly.
9. **"No answer" vs "not indexed":** Cross-module Supervisor diagnostic loop inspecting `files`, `fetchJob`, chunk approval state, and `/knowledge/get` active status.
10. **Long-running knowledge workflows:** Durable SQLAlchemy ORM task store, async polling with backoff, pause/resume across restarts, and governed human/checker approval gates.
11. **Evaluation & safe improvement:** Built-in offline/online evaluation harness tracking retrieval recall, multi-hop completion, groundedness, citation accuracy, abstention precision, and permission correctness—feeding repeated retrieval failures into controlled Knowledge improvement proposals.

---

## 5. Human-in-the-Loop (HITL) Approval & Interactive Feedback Map

Agentic IS is designed as a **collaborative, interactive system** where agents handle the heavy cognitive lifting (document profiling, multi-hop retrieval, chunk inspection, diagnostics) while **humans remain the decision authority at every high-value checkpoint** and continuously improve outcomes through feedback:

| # | Checkpoint | What the Agent Does | Human Approval / Interactive Feedback Role | How Feedback Loops Back |
|---|---|---|---|---|
| **1** | **Goal & Scope Clarification** | Detects missing inputs, ambiguous dates, or multiple eligible knowledge bases; proposes smart defaults with quick-select options. | User answers in natural language or picks options, or steers the goal mid-conversation. | Supervisor updates `TaskPlan` immediately and resumes the cognitive loop. |
| **2** | **Knowledge Creation Plan** | Multimodal Qwen3.5 profiles PDFs + live catalogues; proposes extraction flags, chunking strategy, params, embedding model, and rationale. | **Human approval required** before `POST /api/v1/knowledge/create`. User can ask *"why this strategy?"*, edit any field inline, or request an alternative. | Edited settings and user rationale become binding constraints for creation and future recommendations. |
| **3** | **Template Save / Update / Delete** | Prepares validated template payload when requested; checks compatibility on reuse. | **Human approval required** before any template write (`POST`/`PUT`/`DELETE /template`). | Preserves human-curated presets without unintended overwrites. |
| **4** | **Knowledge Validation via Checker (Mandatory Gate)** | Evaluates all extracted/chunked/visual artifacts, flags anomalies (broken tables, missing footnotes, noisy chunks), and drafts per-chunk recommendations + remarks. | **Mandatory human approval** before `PUT /api/v1/knowledge/{knowledgeId}/chunks`. Reviewer can inspect chunks, approve all/selected, reject with remarks, or ask the Checker Agent to explain flagged issues. | Approved chunks move toward 100% approval & `active` status; rejected chunks and human remarks feed back to Knowledge Processing Agent to propose a corrective reprocessing plan. |
| **5** | **Failure Recovery & Reprocessing** | Diagnoses failed `fetchJob` stages or poor validation outcomes and proposes concrete fixes (e.g., different chunking strategy or page range). | **Human approval required** before triggering `POST /job/retry` or creating a reprocessed version. | Prevents runaway retries and lets the user decide whether to fix inputs, adjust config, or abort. |
| **6** | **Search Config Save / Update & Checker Action** | Recommends or drafts Search config settings (`query_type`, `match_count`, `threshold`, filters) and tests via `/query/test`. | **Human approval required** before `POST /search/config/save`, `PUT /search/config/update`, or `POST /search/config/action/{searchId}` (`approve`/`sent_back`). | Ensures production Search configs remain governed and reviewer-verified. |
| **7** | **Conflicting Evidence & Answer Feedback** | Synthesizes grounded answer, flags conflicting/superseded documents, and exposes hop-by-hop provenance. | User resolves ambiguous source precedence, asks interactive follow-up questions, rates answer/citation quality, or flags missing/bad chunks. | Immediate follow-up triggers targeted re-retrieval in the same task; quality feedback logs structured candidates for future Knowledge improvement. |

---

## 6. Interactive & Adaptive Agentic UI Design

To make the *entire project* both completely agentic and genuinely **interactive with the user** (never a black box or a rigid multi-page wizard), the UI is built as a **Two-Way Conversational Agentic Workspace**:

1. **Unified Conversational Goal Thread:** Users start any Knowledge, Search, or hybrid task in natural language, attach PDFs inline, and converse naturally with the Supervisor and specialist agents at any point (*"Why did you pick Recursive chunking?"*, *"Show me chunks from page 12"*, *"Narrow that search to only 2026 policies"*).
2. **Live Streaming Plan & Reasoning Feed (SSE / WebSocket):** Real-time visibility into what the Supervisor is thinking, which specialist agent is active, which API tools ran (sanitized metadata), live Knowledge job stage progress, and dynamic re-planning steps.
3. **Interactive Contextual Action Cards (Just-in-Time Controls):** Instead of fixed forms, the backend emits typed `UIActionRequest` / `HumanReviewRequest` events that render rich, interactive cards inline inside the conversation:
   - *Interactive Clarification Card:* Clickable suggested choices + free-text input to resolve ambiguity quickly.
   - *Editable Knowledge Plan & Approval Card:* Side-by-side rationale, editable extraction flags/strategy/params/page ranges, live catalogue validation badges, and **Approve & Create / Request Changes** buttons.
   - *Interactive Checker Review Studio:* Filterable chunk list (e.g., *Flagged by Agent*, *All Chunks*, *Tables/Visuals*), side-by-side artifact & quality-finding view, inline remark editor, per-chunk or batch **Approve / Reject & Reprocess** actions, and live `approved / total chunks` progress toward activation.
   - *Interactive Evidence & Answer Explorer:* Grounded response with clickable source citations (doc/page/section), expandable multi-hop retrieval trail, conflict resolution prompt, and inline **Helpful / Needs Refinement / Flag Knowledge Gap** feedback controls.
4. **Always-On User Steering & Control:** Users can pause, steer mid-flight, ask follow-up questions, edit any proposed configuration, approve/reject every consequential action, or cancel the task at any moment, with full task history recoverable across reloads and restarts.

---

## 7. End-to-End Phased Implementation Plan

This plan builds directly on the existing repository state (`intelligent_search/core/` and `intelligent_search/database/models.py` from Phase 2) and sequences delivery from foundation hardening through full non-deterministic autonomy and production rollout.

### Phase 0 — Contract Closure & API Verification (Prerequisite Gate)
**Goal:** Close the remaining Phase 1 OpenAPI/live-behavior gaps so every agent tool adapter is built against verified contracts, never guesses.
- **0.1 Knowledge API contract finalization:**
  - Capture live response examples for `PUT /api/v1/knowledge/{knowledgeId}/chunks`, active-state `GET /api/v1/knowledge/get`, `fetchRequestParam`, `fetchFileTaskStatus`, and template CRUD responses.
  - Reconcile upload HTTP `200` vs `201`, download HTTP `200` PDF bytes & version selection, and refresh OpenAPI snapshot for `extract_footnotes` in templates.
- **0.2 Search API contract finalization:**
  - Confirm Search API base origin, representative success/error payloads for config CRUD and test/production queries, `filter_on_methods` casing (`lexical`/`semantic` vs `Lexical`/`Semantic`), query-type conditional rules, and result provenance fields (`doc_id`, `chunk_id`, page/section metadata).
- **0.3 Multimodal LiteLLM contract verification:**
  - Confirm exact OpenAI-compatible HTTP payload format accepted by the organization's Qwen3.5 deployment (page images + extracted text) and token/size limits.
- **Exit Criterion:** Signed-off typed Pydantic adapter contracts for Knowledge API, Search API, and LiteLLM HTTP.

### Phase 1 — Complete the Agentic Runtime Foundation (Finish Phase 2)
**Goal:** Harden `intelligent_search/core/` and `intelligent_search/database/` to support non-deterministic cognitive loops safely.
- **1.1 End-to-End Budget & Circuit-Breaker Enforcement:** Enforce per-task and per-agent limits (max iterations, tool calls, tokens, cost, wall-clock timeout) across `runner.py` and `tools.py`.
- **1.2 Authenticated Principal & Realm Scope Context:** Replace caller-provided scope with server-side authenticated identity/realm/project context bound to every tool grant and state record.
- **1.3 Durable Task Store & Event Stream (`state_store.py`, `database/models.py`):**
  - Add task listing, active-job recovery queries, optimistic locking, and append-only event streaming using **SQLAlchemy ORM only** (no raw SQL).
  - Add Alembic migrations and production DB configurability (SQLite for local dev, PostgreSQL/Oracle for multi-instance prod).
- **1.4 Cognitive Loop & Structured Output Primitives:**
  - Support ReAct / Plan-Act-Observe-Reflect loops with strict Pydantic structured outputs, automatic schema-repair retries, and optional integration with the user's Structure Validation service.
- **1.5 Error Normalization & Observability:** Normalize retryable vs terminal HTTP/API/LLM errors; emit correlation IDs and metadata-only audit trails (no raw documents or secrets in logs).
- **Exit Criterion:** Foundation unit/integration tests pass with an approved tool call producing schema-valid output, enforced budgets, and persisted ORM state.

### Phase 2 — Typed Knowledge & Search API Tool Adapters (`intelligent_search/tools/`)
**Goal:** Build the complete, permission-checked, deterministic tool layer over existing Knowledge and Search APIs.
- **2.1 Knowledge Tool Suite:**
  - Read tools: `list_files`, `download_file`, `get_strategies`, `get_strategy_params`, `get_embedding_models`, `list_templates`, `get_template`, `get_knowledge`, `fetch_job`, `fetch_job_request_params`, `fetch_file_task_status`, `get_chunks`, `get_chunk_versions`, `get_approval_state`.
  - Write/Governed tools (explicit grant + policy gate): `upload_files`, `create_knowledge`, `retry_job`, `approve_chunks` (`PUT /{knowledgeId}/chunks`), `save_template`, `update_template`, `delete_template`.
- **2.2 Search Tool Suite:**
  - Read tools: `list_search_configs`, `get_search_config`, `get_knowledge_params`, `get_dropdown_values`, `run_production_search`, `run_test_search`.
  - Write/Governed tools (explicit grant + policy gate): `save_search_config`, `update_search_config`, `checker_search_action`.
- **2.3 Deterministic Validators:** Catalogue validator, PDF page-range validator, reserved filter-key guard (`text`/`embedding`), and custom DSL policy guard.
- **Exit Criterion:** All tool adapters verified against live/staging Knowledge and Search APIs with server-side JWTs and audit logging.

### Phase 3 — Non-Deterministic Supervisor & Cognitive Orchestration (`agents/supervisor/`, `orchestration/`)
**Goal:** Build the dynamic brain that drives the entire application without hardcoded step workflows.
- **3.1 Supervisor Cognitive Engine:**
  - Implements `Observe → Reason → Plan → Act → Reflect → Re-plan` over durable task state.
  - Dynamically generates and updates a living `TaskPlan` (persisted in ORM) as observations arrive.
- **3.2 Dynamic Clarification & Human-in-the-Loop Pause/Resume:**
  - Suspends tasks cleanly in `waiting_for_user` or `waiting_for_approval` states and resumes from exact state upon user response or server restart.
- **3.3 Async Job Monitor & Recovery:**
  - Non-blocking bounded polling with exponential backoff for `fetchJob` and `/knowledge/get`, reconciling stage transitions (`download → extraction → chunking || visual_intelligence → consolidation → index → under_review → approved → embedding → active`).
- **3.4 Cross-Module Diagnostic Reasoning:**
  - Allows the Supervisor to dynamically pivot between Search and Knowledge tools to diagnose missing/unsearchable documents.
- **Exit Criterion:** Supervisor dynamically plans, clarifies, pauses, resumes, and routes multi-step goals end-to-end with durable state.

### Phase 4 — Agentic Knowledge Module (`agents/knowledge_processing/`, `agents/knowledge_validation/`)
**Goal:** Make document-to-searchable-knowledge completely agentic.
- **4.1 Knowledge Processing Agent:**
  - PDF text + page-image extraction pipeline tailored to org Qwen3.5 LiteLLM HTTP limits.
  - Multimodal reasoning to propose extraction flags, chunking strategy, parameters, and embedding model with transparent rationale.
  - Template reuse reasoning (respecting user template constraints, flagging catalogue incompatibilities).
  - Pre-submit deterministic validation + interactive user review/edit before `POST /api/v1/knowledge/create`.
- **4.2 Knowledge Validation & Checker Agent (Human-Approved Workflow):**
  - Artifact-based chunk quality assessment (coherence, table/visual fidelity, footnotes, completeness) with prioritized flagging of problematic chunks.
  - **Mandatory human-in-the-loop approval gate:** presents Checker findings, chunk previews, and recommended decisions/remarks to the human reviewer; submits `PUT /api/v1/knowledge/{knowledgeId}/chunks` **only** with explicit human approval while tracking 100% chunk approval coverage.
  - Interactive feedback loop: human rejections and remarks automatically route back to the Supervisor/Knowledge Processing Agent to diagnose root causes and propose bounded reprocessing options.
  - Active-state confirmation via `GET /api/v1/knowledge/get` before announcing searchability.
- **Exit Criterion:** End-to-end user goal *"Make these PDFs searchable"* runs interactively from upload → multimodal planning → human review/approval → create → job monitoring → Checker evaluation + human chunk approval → confirmed `active` knowledge.

### Phase 5 — Agentic Search Module (`agents/query_understanding/`, `agents/retrieval_optimization/`, `agents/answer_generation/`)
**Goal:** Make question-to-grounded-answer completely agentic, multi-hop, and self-evaluating.
- **5.1 Query Understanding & Planning Agent:**
  - Intent, entity, temporal, comparison, multi-hop, and aggregation analysis.
  - Permission-scoped discovery of active knowledge and saved Search configs.
  - Ambiguity detection and targeted clarification generation.
- **5.2 Retrieval Optimization Agent:**
  - Dynamic multi-hop execution loop via Search APIs with runtime filters and evidence-coverage scoring after every call.
  - Adaptive query reformulation, hop expansion, and early stopping within budget.
- **5.3 Answer Generation & Evaluation Agent:**
  - Evidence-grounded synthesis with strict provenance citations.
  - Conflict/supersession detection and temporal/scope labeling.
  - Self-critique loop that triggers bounded re-retrieval when fillable gaps exist, or abstains cleanly when evidence is absent.
- **5.4 Interactive User Feedback & Cross-Module Improvement Loop:**
  - Capture user feedback on answers, citations, and unresolved conflicts directly inside the task thread to trigger immediate follow-up retrieval or log structured candidates for controlled Knowledge improvement reviews.
- **Exit Criterion:** Multi-part, ambiguous, conflicting, and unanswerable questions are handled accurately with verifiable citations, clean abstentions, and cross-module *"not indexed"* diagnostics.

### Phase 6 — Interactive Agentic Workspace UI & Backend API (`intelligent_search/web/`, `ui/`)
**Goal:** Deliver the two-way conversational, human-in-the-loop agentic user experience.
- **6.1 FastAPI Application & Real-Time Streaming:**
  - Endpoints for task creation, interactive chat/steering messages, human approval/rejection & feedback submissions (plans, Checker chunks, Search configs, retries), task pause/cancel, file upload, and SSE/WebSocket live event streaming.
- **6.2 Interactive Frontend Workspace:**
  - Conversational goal thread + inline file attachment + mid-flight user steering.
  - Live reasoning/plan timeline + job stage tracker.
  - Interactive contextual cards for clarifications, editable Knowledge plan previews, **Interactive Checker Review Studio** (chunk inspection, agent findings, approve/reject/remark controls), and interactive citation/answer feedback explorers.
  - Feature-flag / fallback toggle to switch back to legacy non-agentic IS operations if needed during rollout.
- **Exit Criterion:** Users interactively collaborate with agents to complete both Knowledge and Search journeys—including human-approved Checker validation—from one unified, resumable workspace.

### Phase 7 — Evaluation Harness, Security Hardening & Phased Production Rollout (`tests/`)
**Goal:** Prove quality, safety, and ROI against the non-agentic IS baseline before expanding autonomy.
- **7.1 Baseline Capture:** Measure current non-agentic IS baselines (upload-to-active time, config error rate, search relevance, user effort).
- **7.2 Automated Agentic Evaluation Suite:**
  - Representative benchmark covering single-hop, multi-hop, temporal, conflicting-source, visual/table PDF, permission-boundary, and unanswerable/unindexed queries.
  - Separate metrics for retrieval recall/coverage, answer faithfulness/groundedness, citation accuracy, abstention precision, checker false-approval/false-rejection rates, and permission leakage (must be 0%).
- **7.3 Security, Resilience & Load Testing:**
  - Prompt-injection & tool-escalation red-teaming (confirm prompt text cannot grant write permissions or bypass realm filters).
  - Restart/recovery chaos tests for long-running Knowledge tasks.
  - Concurrency testing against shared production DB.
- **7.4 Gradual Rollout & Autonomy Expansion:**
  - Stage 1: Shadow / assisted mode (human approves every side effect).
  - Stage 2: Scoped pilot per realm/workflow with kill-switch fallback to current IS.
  - Stage 3: Expand bounded autonomy only where evaluation metrics meet business thresholds.

---

## 8. Target Repository Structure

Aligns with the existing directory layout in `intelligent_search/`:

```text
intelligent_search/
├── core/                         # Existing Phase 2 runtime foundation (contracts, runner, state_store, tools, llm, policies, prompts, observability, human_review)
├── database/                     # SQLAlchemy ORM models, session management, Alembic migrations
├── schemas/                      # Domain Pydantic schemas (Knowledge, Search, UI events, TaskPlan, EvidenceChain)
├── tools/                        # Typed, permission-checked Knowledge API & Search API adapters + deterministic validators
├── orchestration/                # Non-deterministic cognitive loop engine, async job monitor, budget controller
├── agents/
│   ├── prompts/                  # Versioned system & reasoning prompt catalog
│   ├── supervisor/               # Supervisor Agent (dynamic planning, routing, reflection, cross-module diagnosis)
│   ├── knowledge_processing/     # Multimodal profiling, catalogue reasoning, template & create planning
│   ├── knowledge_validation/     # Artifact quality evaluation & governed chunk approval
│   ├── query_understanding/      # Intent, scope, temporal & multi-hop query planning
│   ├── retrieval_optimization/   # Iterative search execution & evidence-coverage loop
│   └── answer_generation/        # Grounded synthesis, conflict detection & self-evaluation
└── web/                          # FastAPI routes, auth middleware, SSE/WebSocket task event streaming
ui/                               # Adaptive Agentic Workspace frontend
tests/                            # Unit, contract, cognitive-loop, security/red-team & RAG evaluation suites
```

---

## 9. Business Success Metrics & Governance Gates

Success is never measured by model confidence alone. Release gates require measured improvement over the current non-agentic IS baseline across:

- **Knowledge Efficiency & Quality:** Time/effort from upload to `active` knowledge; valid create-request rate; configuration correction rate; job completion & recovery rate; Checker false-approval and false-rejection rates.
- **Search & Answer Quality:** Retrieval relevance and evidence coverage; multi-hop completion rate; answer faithfulness/groundedness; citation accuracy; conflict/freshness handling accuracy; correct distinction between *"no evidence"*, *"inaccessible"*, *"inactive"*, and *"processing/under_review"*.
- **Security & Governance:** Zero unauthorized cross-realm leakage; 100% policy enforcement on write/approval tools; complete correlation-ID audit trail with zero raw secrets/documents in logs.
- **Operational Economics:** End-to-end latency, token/tool cost per completed task, clarification burden, user task completion rate, and adoption/satisfaction.
