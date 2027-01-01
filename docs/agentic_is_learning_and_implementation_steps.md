# Agentic IS — Step-by-Step Learning & Implementation Guide

**Purpose:** A practical, hands-on sequence for building the **Agentic Intelligent Search** application from the ground up so you can learn and understand every layer of an agentic system as you build it.  
**Master Reference:** [`fully_agentic_intelligent_search_plan.md`](fully_agentic_intelligent_search_plan.md)

---

## How to Approach Building an Agentic App

Do not try to build all six agents, all API integrations, and the full UI at once. Instead, build **one vertical slice at a time**, following this order:

1. **Understand the runtime foundation** (contracts, runner, state store, tools, LLM client)
2. **Harden guardrails & run a minimal bounded agent**
3. **Build typed API tools** (Knowledge & Search API adapters)
4. **Build the non-deterministic Supervisor loop & HITL pause/resume**
5. **Implement the Search vertical slice** (read-only, fast to test)
6. **Implement the Knowledge + Human-Approved Checker vertical slice** (stateful, async, multimodal)
7. **Build the Interactive Workspace UI & Evaluation Suite**

---

## Step 1: Understand the Core Runtime Foundation (`intelligent_search/core/`)

Before writing any domain agent, read the existing Phase 2 foundation files to see how an enterprise agentic runtime separates **non-deterministic reasoning** from **deterministic execution**:

- **Agent Protocol & Contracts:** [`intelligent_search/core/agent.py`](../intelligent_search/core/agent.py) and [`intelligent_search/core/contracts.py`](../intelligent_search/core/contracts.py)
  - Every agent implements `Agent.run(request: AgentRequest) -> AgentResponse`.
  - Inputs, outputs, limits, decisions, metrics, and errors are strictly typed with Pydantic.
- **Bounded Runner:** [`intelligent_search/core/runner.py`](../intelligent_search/core/runner.py)
  - `AgentRunner` enforces timeouts, validates correlation IDs, updates workflow state, and prevents terminal workflows from running again.
- **Durable State Store (SQLAlchemy ORM):** [`intelligent_search/core/state_store.py`](../intelligent_search/core/state_store.py) and [`intelligent_search/database/models.py`](../intelligent_search/database/models.py)
  - `SQLiteWorkflowStore` persists workflow state, optimistic revisions, budget counters, and append-only audit events outside the LLM's context window.
- **Tool Registry & Authorization:** [`intelligent_search/core/tools.py`](../intelligent_search/core/tools.py)
  - Tools have an explicit side-effect class and allowlist; write tools are denied unless backend context grants permission.
- **LLM Gateway & Structured Output:** [`intelligent_search/core/llm.py`](../intelligent_search/core/llm.py), [`intelligent_search/core/structured_output.py`](../intelligent_search/core/structured_output.py), and [`intelligent_search/core/human_review.py`](../intelligent_search/core/human_review.py)
  - Calls the organization's LiteLLM HTTP `/chat/completions` endpoint directly and parses responses into strict schemas.

**Key takeaway:** An agentic application is not just an LLM prompt—it is a **durable state machine + typed tool registry + bounded execution runner**.

---

## Step 2: Finish Runtime Guardrails & Build Your First Minimal Agent (Phase 1)

1. **Enforce budgets end-to-end:** Connect max iterations, tool calls, tokens, and cost limits across `runner.py` and `tools.py`.
2. **Bind authenticated principal context:** Ensure user/realm/project scope comes from authenticated backend context rather than caller-supplied strings.
3. **Create a minimal learning agent:**
   - Subclass `Agent` in a small test/prototype module.
   - Have it call `llm.py`, invoke one read-only mock tool through `tools.py`, parse output with `structured_output.py`, and return a valid `AgentResponse`.
4. **Verify with `pytest`:** Write a test in [`tests/`](../tests) that creates a workflow task, runs your agent via `AgentRunner`, and asserts the persisted state and audit events in SQLite.

**What you learn:** How **Observe → Reason → Act** works in code, how structured JSON outputs are enforced, and how state is persisted across runs.

---

## Step 3: Build Typed Knowledge & Search API Tool Adapters (`intelligent_search/tools/`)

Agents are only as capable as their tools. Before writing domain agents:

1. **Close Phase 0 API contract gaps:** Confirm live response payloads for Knowledge (`/chunks`, `/get`, `/fetchJob`, `/template`) and Search (API origin, `/config`, `/query`, `/query/test`, provenance fields).
2. **Implement narrow, typed tool adapters:**
   - **Knowledge Read Tools:** `list_files`, `download_file`, `get_strategies`, `get_strategy_params`, `get_embedding_models`, `list_templates`, `get_template`, `get_knowledge`, `fetch_job`, `fetch_file_task_status`, `get_chunks`, `get_approval_state`.
   - **Knowledge Write/Governed Tools:** `upload_files`, `create_knowledge`, `retry_job`, `approve_chunks` (`PUT /api/v1/knowledge/{knowledgeId}/chunks`), `save_template`, `update_template`, `delete_template`.
   - **Search Read Tools:** `list_search_configs`, `get_search_config`, `get_knowledge_params`, `run_production_search`, `run_test_search`.
   - **Search Write/Governed Tools:** `save_search_config`, `update_search_config`, `checker_search_action`.
3. **Add deterministic validators:** Validate PDF page ranges against actual page counts, validate strategy parameters against live `/master/strategyParam`, block reserved `text`/`embedding` filter keys, and restrict `custom_query` DSL.

**What you learn:** The **API-only tool boundary**—how to give an LLM safe, typed capabilities over enterprise REST APIs without exposing JWTs or allowing arbitrary HTTP calls.

---

## Step 4: Build the Non-Deterministic Cognitive Loop & Supervisor (`agents/supervisor/`, `orchestration/`)

Replace hardcoded step-by-step control flow with a dynamic decision loop:

1. **Implement the Supervisor cognitive loop (`Observe → Reason → Plan → Act → Reflect → Re-plan`):**
   - Read current `WorkflowState`, user goal, observations, and remaining budget.
   - Ask the LLM to choose the next action dynamically: `ask_user`, `delegate_to_agent`, `call_tool`, `request_human_approval`, `monitor_job`, or `finish`.
   - Execute the action, append the real observation to durable state, and re-evaluate.
2. **Implement Human-in-the-Loop (HITL) pause and resume:**
   - When the Supervisor needs user clarification or human approval, persist the task in `waiting_for_user` / `waiting_for_approval` and exit the loop cleanly.
   - When the user replies or approves, resume the exact `TaskPlan` from SQLAlchemy ORM state.
3. **Add cross-module diagnostic routing:** Allow the Supervisor to pivot from a failed/empty Search to Knowledge tools (`fetchJob`, `/knowledge/get`) to check whether a document is missing, `under_review`, or failed.

**What you learn:** How **non-deterministic orchestration** works in practice—the LLM dynamically decides what happens next based on real tool observations, while the Supervisor enforces budgets and HITL pauses.

---

## Step 5: Implement the Agentic Search Vertical Slice (`agents/query_understanding/`, `agents/retrieval_optimization/`, `agents/answer_generation/`)

Start with the **Search Module** first because it is mostly read-only and fast to iterate on:

1. **Query Understanding & Planning Agent:**
   - Extracts intent, entities, date constraints, and subquestions.
   - Discovers active (`is_active: true`) knowledge and authorized Search configs within the user's realm.
   - Triggers a clarifying question if scope is ambiguous.
2. **Retrieval Optimization Agent:**
   - Executes `run_production_search` (and `run_test_search` where permitted).
   - Evaluates evidence coverage after each call and issues bounded follow-up queries for missing hops.
3. **Answer Generation & Evaluation Agent:**
   - Synthesizes a response strictly from retrieved passages with source citations (doc, page, section).
   - Detects conflicting or superseded documents and abstains cleanly when evidence is insufficient.
   - Self-evaluates faithfulness/completeness and requests targeted re-retrieval if a fillable gap remains.

**What you learn:** **Multi-agent collaboration** and **self-correcting retrieval loops** (`Plan → Search → Evaluate Coverage → Re-search → Synthesize`).

---

## Step 6: Implement the Agentic Knowledge & Human-Approved Checker Slice (`agents/knowledge_processing/`, `agents/knowledge_validation/`)

Now build the stateful, multimodal, human-approved Knowledge lifecycle:

1. **Knowledge Processing Agent:**
   - Downloads uploaded PDFs and profiles text + page images via the organization's multimodal Qwen3.5 LiteLLM endpoint.
   - Reads live master catalogues (`strategy`, `strategyParam`, `model`) and any user-selected template, then proposes a validated `CreateKnowledgePayload` with clear rationale.
   - **HITL Gate:** Pauses for human review/edit/approval before calling `POST /api/v1/knowledge/create`.
2. **Async Job Monitor (Supervisor):**
   - Polls `GET /api/v1/knowledge/fetchJob` with bounded exponential backoff using string `status_id` labels (`in_progress`, `failed`, etc.) until processing finishes.
3. **Knowledge Validation & Checker Agent:**
   - Inspects actual extracted/chunked/visual artifacts (`GET /api/v1/knowledge/{knowledgeId}/chunks`), flags anomalies (broken tables, missing footnotes, noisy chunks), and drafts recommended per-chunk decisions and remarks.
   - **Mandatory HITL Gate:** Presents recommendations to the human reviewer and submits `PUT /api/v1/knowledge/{knowledgeId}/chunks` **only after explicit human approval**, tracking 100% chunk approval coverage.
   - Human rejections and remarks feed back to the Knowledge Processing Agent to propose a corrective reprocessing configuration.
   - Supervisor confirms `status == "active"` and `is_active == true` via `GET /api/v1/knowledge/get` before announcing searchability.

**What you learn:** Building **multimodal agents**, managing **long-running async jobs**, and wiring **human-in-the-loop feedback loops** into agentic workflows.

---

## Step 7: Build the Interactive Workspace UI & Evaluation Suite (`intelligent_search/web/`, `ui/`, `tests/`)

1. **FastAPI + Real-Time Streaming (`intelligent_search/web/`):**
   - Expose endpoints for starting tasks, sending user steering/clarification replies, submitting human approvals/rejections (plans, Checker chunks, Search configs, retries), cancelling tasks, uploading files, and streaming live events via SSE/WebSocket.
2. **Interactive Agentic Workspace (`ui/`):**
   - Build a unified conversational workspace with a live plan/reasoning feed and contextual action cards (Clarification Card, Editable Knowledge Plan Card, **Interactive Checker Review Studio**, and Citation/Evidence Explorer with answer feedback controls).
3. **Automated Evaluation & Red-Teaming (`tests/`):**
   - Evaluate multi-hop retrieval coverage, citation faithfulness, conflict detection, abstention accuracy, Checker false-approval/rejection rates, and cross-realm permission isolation (must be 0% leakage).

**What you learn:** How to connect non-deterministic backend agents to an **interactive, transparent human-in-the-loop UI** and how to measure agent quality objectively before production rollout.
