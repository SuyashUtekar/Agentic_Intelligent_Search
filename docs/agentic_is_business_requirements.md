# Agentic Intelligent Search — Business Use Cases and Requirements

**Purpose:** Explain the business reason for evolving Intelligent Search and
define what the Agentic IS product must support.
**Status:** Working baseline derived from the current flow and user-confirmed
Knowledge/Search API behavior. Quantitative targets remain to be set from a
baseline.

## 1. Business objective

Evolve Intelligent Search from a user-stepped configuration and retrieval
experience into a goal-driven application. A user describes the outcome; the
application interprets the goal, gathers missing information, coordinates
Knowledge and Search work, adapts after observing results, and returns a
reviewable outcome. The user remains in control of consequential decisions.

The application uses agents for context-dependent decisions. It uses typed
Knowledge and Search API tools for platform operations. The Knowledge API
owns its internal processing pipeline; the Search API owns retrieval
infrastructure.

## 2. Use cases for converting current IS into Agentic IS

| ID | Current business activity | Agentic IS improvement | Business value |
|---|---|---|---|
| C-01 | User moves through a fixed sequence to upload files and configure knowledge | User starts with a goal such as “make these files searchable.” The Supervisor asks for required missing details and shows structured controls only when useful. | Less navigation and less need to understand every configuration before starting |
| C-02 | User manually chooses extraction, embedding and chunking settings | Knowledge Processing Agent reviews the files and current Knowledge API catalogues, then proposes a constrained configuration with rationale. The user can review/edit it. | Better guidance and fewer invalid configuration attempts |
| C-03 | User must track long-running processing and interpret status | Supervisor stores the task and job IDs, monitors API status, explains progress, and resumes or escalates according to policy. | More understandable processing and recoverable work |
| C-04 | Knowledge approval is a separate lifecycle concern | Checker Agent evaluates chunks; the whole knowledge stays `under_review` until every chunk is approved. Supervisor checks `/knowledge/get` and reports searchable only when active. | Clear approval and publication state |
| C-05 | User must know which knowledge and search configuration to choose | Query planning identifies accessible, active knowledge and a suitable saved Search configuration, asking the user when selection is unclear. | Easier access to relevant sources with access restrictions preserved |
| C-06 | A single search may not answer a multi-part question | Retrieval agent can form subqueries, observe evidence, and conduct bounded follow-up searches through the Search API. | Better coverage for complex questions |
| C-07 | Search results require users to assemble evidence into an answer | Answer agent produces a response grounded in returned source metadata and identifies gaps when evidence is insufficient. | Faster answers with traceable supporting material |

## 3. Recurring hard problems in real-world RAG and enterprise search

These are persistent, partially solved deployment challenges, not claims
that every RAG product fails in every case. Agentic coordination can improve
how the application responds, but it cannot compensate for missing APIs,
poor source data, absent permissions metadata or weak evaluation. Research
benchmarks and vendor guidance document several of these limits: multi-hop
questions need evidence from multiple places; corpus-wide questions can
exceed ordinary passage retrieval; and long visual documents require finding
evidence across pages, tables, charts and layout. See the
[`MultiHop-RAG benchmark`](https://arxiv.org/abs/2401.15391),
[`GraphRAG research`](https://arxiv.org/abs/2404.16130),
[`MMLongBench-Doc`](https://arxiv.org/abs/2407.01523), and the
[`RAG evaluation survey`](https://arxiv.org/abs/2405.07437).

| Real-world use case | Why conventional IS/RAG can struggle | Agentic IS response and prerequisite |
|---|---|---|
| **Cross-document, multi-hop questions** — “Which exception applies to this customer, considering the current policy and its amendment?” | A single top-k retrieval can find the base policy but miss the exception or amendment needed to complete the evidence chain. | Query Planning decomposes the question; Retrieval performs bounded follow-up searches and checks evidence coverage. Search APIs must support useful filters, metadata and source references. The agent must abstain or ask when a required hop is missing. |
| **Corpus-wide synthesis and trends** — “What are the recurring causes across all incident reports?” | Passage retrieval is optimized for local matches and may not represent the whole corpus or its distribution. | Route suitable questions to hierarchical or graph-based global analysis, and label the coverage and time window. Search APIs need corpus-level aggregation or an explicitly scoped summarization capability; an agent must not imply exhaustive coverage from a few retrieved passages. |
| **Find, inspect, compare, then answer** — locate a document, open the relevant sections, compare versions, and explain the difference. | A fixed result list often gives snippets without enough context, or fails to inspect the next relevant source after the first result. | The retrieval agent iterates through search and document-inspection tools, retaining provenance and a bounded evidence trail. The current Search API must expose document/page/section references and, if needed, a way to fetch relevant content. |
| **Conflicting or superseded guidance** — policy, procedure and FAQ disagree, or an older edition is retrieved beside a newer one. | Similarity ranking does not establish authority, effective date, approval state or supersession. Averaging contradictory text creates unsafe answers. | Rank using governed source authority and version metadata; state the conflict and dates, prefer an approved current source only when policy defines that rule, otherwise ask or abstain. Knowledge ingestion and Search results need version, effective-date and approval metadata. |
| **As-of-date and changing knowledge** — answer what the rule was on a past date, or what is effective today. | Freshness is hard to infer from text alone; new and old copies can coexist, and an index may lag its source. | Query planning captures the requested date; retrieval filters by effective period and reports source/index freshness. Requires reliable timestamps, version lifecycle and refresh signals from Knowledge/Search APIs. |
| **Permission-aware answers across realms or teams** — users can search only documents they are authorized to see. | A model prompt is not an access-control mechanism. Filtering only after retrieval can leak snippets into model context, logs or traces. | Enforce identity and realm scope at every API retrieval and tool call, before content reaches the model. The application needs authenticated principal context, permission-aware Search API behavior, and audit coverage. Microsoft documents permission filtering as a query-time requirement for enterprise RAG ([security guidance](https://learn.microsoft.com/azure/architecture/ai-ml/guide/secure-multitenant-rag)). |
| **Tables, charts, diagrams and scanned PDFs** — answer from a chart legend, footnote, table row or diagram relationship. | Flattened text can lose layout, links between labels and values, and page-local visual context. Long-document multimodal benchmarks still show substantial difficulty on evidence spanning heterogeneous elements. | Use the multimodal Knowledge Processing Agent when available, preserve page and element references, and return visual evidence for user verification. The current Knowledge API must preserve or expose extracted table/image content and source locations; visual model input alone does not guarantee correctness. |
| **Numbers and aggregate questions** — calculate totals, compare cohorts, count exceptions, or reconcile figures across reports. | Semantic retrieval returns likely passages, not necessarily a complete population or a reliable calculation. | Route calculations to an approved structured-data or deterministic calculation API, then retrieve documents for explanation and evidence. If only document Search is available, state the sample scope and do not present it as a complete aggregate. |
| **“No answer” versus “not indexed”** — distinguish absent evidence from a failed upload, incomplete extraction, pending approval or inactive knowledge. | Search returning no results cannot explain whether the content is absent, inaccessible, not processed, or simply missed by retrieval. | Supervisor checks upload/job/knowledge lifecycle and reports the specific state. This fits Agentic IS’s confirmed Knowledge APIs (`fetchJob`, `get`) and active-state rules; Search needs a clear no-results response and traceable source scope. |
| **Long-running knowledge workflows** — create knowledge, monitor processors, wait for every chunk review and only then make it searchable. | A chat answer flow does not manage durable tasks, pauses, retries, user decisions or approval gates. | Supervisor persists task state, resumes after interruption, monitors job stages, delegates chunk review, and confirms active status before declaring success. Use the existing Knowledge API as the tool boundary and keep Checker approval governed. |
| **Evaluation and safe improvement** — prove whether answers are grounded, complete, current and useful, and find regressions after changes. | Retrieval and generation interact; a plausible answer or model confidence does not establish evidence coverage or correctness. | Keep a representative query set, evaluate retrieval and answer evidence separately and end-to-end, record citations and abstentions, and review failures before changing templates or Knowledge. The RAG survey discusses evaluation across relevance, faithfulness, accuracy and system behavior. |

**Scope note:** Agentic IS can route, clarify, inspect, retry within limits,
and explain uncertainty. It does not create enterprise permissions, source
version metadata, corpus-wide analytics, structured calculation endpoints,
or multimodal extraction capabilities by itself. Those are platform/API
dependencies to record explicitly during capability mapping.

## 4. Business use cases in Agentic IS

### Knowledge Module

1. **Create knowledge from documents:** upload one or more documents, specify
   the goal, and receive a proposed knowledge configuration. The agent uses
   current strategy, parameter and embedding catalogues. Before the create
   side effect, the user reviews the final request.
2. **Follow knowledge processing:** monitor the returned `job_id`, show stage
   status, explain failures from available API details, and preserve task state
   through pauses or restarts.
3. **Validate and approve chunks:** assess actual processing artifacts and
   submit chunk decisions through the confirmed Checker API. Knowledge-level
   approval occurs only after all chunks are approved.
4. **Confirm availability:** use Knowledge API state, including `is_active`
   and `status`, before making knowledge available to search.
5. **Reuse a template:** load a user-selected template, revalidate its values
   against current catalogues, and combine it with the current files and
   knowledge name.

### Search Module

6. **Answer a natural-language question:** identify relevant active knowledge
   within the user's realm/access scope, use a saved Search configuration, and
   return evidence-grounded results.
7. **Handle ambiguity:** ask the user to clarify the question or select among
   eligible knowledge sources when the intent or scope is unclear.
8. **Refine incomplete retrieval:** identify uncovered parts of the question,
   re-plan or issue a bounded follow-up query, and report unresolved gaps.
9. **Support future knowledge improvement:** use repeated retrieval failures
   as evidence for a controlled Knowledge quality review and candidate
   improvement. This is a later capability and requires separate promotion
   policy.

## 5. Business requirements

### Functional requirements

| ID | Requirement | Acceptance condition |
|---|---|---|
| BR-01 | Goal-driven interaction | A user can start a Knowledge or Search task with an outcome, and the Supervisor chooses the next workflow step from goal and task state. |
| BR-02 | Adaptive clarification | The application requests required missing information, stores the user's reply in the same task, and resumes from that point. |
| BR-03 | Reviewable Knowledge plan | For document-based creation, the system presents the perspective, strategy, parameters, rationale and validation result derived from the file and current API catalogue. |
| BR-04 | Constrained creation request | The final create request matches the Knowledge API schema and current master values; explicit user choices are preserved. |
| BR-05 | Controlled side effects | Knowledge creation, template changes, Search configuration writes and Checker approval use typed, authorized API tools. Consequential actions follow the configured user/policy approval rule. |
| BR-06 | Durable task tracking | A task retains its status, current agent/step, Knowledge `knowledge_id`, processing `job_id`, decision history, errors and correlation IDs. It can resume or reconcile after restart. |
| BR-07 | Accurate processing lifecycle | Supervisor uses the string `fetchJob.status_id` values and stage statuses. It does not report completion based only on a model response. |
| BR-08 | All-chunks approval | Knowledge remains `under_review` until every chunk is approved by the Checker Agent. The system checks Knowledge state before reporting approval or search availability. |
| BR-09 | Search eligibility | Retrieval uses Knowledge that is active (`is_active: true` and active status) and accessible within the authenticated user's scope. |
| BR-10 | Adaptive Search | The query-planning and retrieval agents may select or refine plans from observed results, under iteration/time/tool limits and Search API contracts. |
| BR-11 | Grounded answers | Answers cite source information returned by Search APIs; when evidence is missing or conflicting, the system qualifies, asks, or abstains. |
| BR-12 | User control | The user can respond to questions, review/edit proposals, authorize actions when required, and stop a running task. |
| BR-13 | Task visibility | The workspace shows current plan, progress, questions, decisions, blockers and result for one durable task across both modules. |
| BR-14 | Template reuse | User-selected Knowledge templates can prefill compatible settings, which are checked against live catalogues. |
| BR-15 | Evidence-chain retrieval | For multi-part questions, the system can form bounded subqueries, track which evidence supports each part, and expose unresolved parts. |
| BR-16 | Conflict and time handling | Where source metadata supports it, the system identifies conflicting or superseded evidence and applies only an explicit authority/date policy; otherwise it asks or abstains. |
| BR-17 | Scope-aware answers | The response states the selected knowledge/time scope and distinguishes “no evidence found” from known ingestion, approval, access or freshness blockers when APIs expose those states. |
| BR-18 | Evidence provenance | Search answers preserve source identifiers and available document/page/section references so users can inspect supporting evidence. |

### Non-functional and governance requirements

- **API boundary:** agents use application-facing Knowledge and Search APIs.
  They do not call Kafka, processors, Oracle, MinIO, Elasticsearch or Vector
  Service directly.
- **Authentication and scope:** keep JWTs server-side. Apply user, realm and
  project authorization in the backend and API; prompt instructions do not
  grant permissions.
- **Bounded autonomy:** configure limits for iterations, tool calls, execution
  time, tokens and cost. Escalate when an action is outside agent authority.
- **Reliability:** use idempotency where supported, bounded retries for
  transient failures, explicit failure states and reconciliation after restart.
- **Auditability:** record agent/version, prompt version, decisions, tool
  metadata, approvals and outcomes with correlation IDs. Avoid logging raw
  document content or credentials.
- **Data handling:** persist references and minimal task metadata; protect
  documents and generated evidence according to existing organization policy.
- **Explainability:** show why the system selected a route or requested user
  input, and show evidence behind consequential recommendations.
- **Accessibility and usability:** preserve clear structured controls for
  settings and approvals inside the adaptive workspace.
- **Performance and scale:** establish service-level targets from current IS
  baselines before production rollout; support concurrent tasks without
  relying on process-local state.
- **Model gateway:** call the organization-hosted LiteLLM endpoint over HTTP;
  do not install a LiteLLM client library or expose API credentials to the
  browser or model prompts.
- **Persistence implementation:** use SQLAlchemy ORM models and ORM queries
  for application database operations; do not add handwritten SQL queries.

## 6. Conversion and rollout requirements

1. Inventory the current Knowledge and Search capabilities and map each to an
   Agentic IS agent, API tool, user interaction or unchanged platform service.
2. Preserve existing API behavior and deterministic operations; introduce the
   agentic workspace as the user-level orchestration experience.
3. Roll out by workflow and scope, with a way to disable the agentic path and
   return to existing supported operations if needed.
4. Use real Knowledge, Search and organization LiteLLM APIs in integration.
   Do not fabricate master data, files, responses or successful outcomes.
5. Compare against a measured current-IS baseline. Agree target thresholds
   after gathering baseline completion time, error rates, search quality,
   adoption and operating cost.
6. Expand autonomy only after evaluation demonstrates acceptable quality,
   authorization behavior and recovery.

## 7. Measures of business success

Capture baselines and set thresholds with business owners for:

- Time and user effort from document upload to active/searchable knowledge.
- Valid knowledge-creation rate and configuration correction rate.
- Job completion, recovery and escalation rates.
- Checker false-approval and false-rejection rates.
- Search relevance, evidence coverage, answer groundedness and citation
  coverage.
- Multi-hop evidence completion, conflict detection, freshness and
  permission-filtering correctness for the use cases enabled by API metadata.
- Correct distinction among no result, inaccessible source, inactive
  knowledge and incomplete processing when the APIs expose those states.
- User task completion, clarification burden, adoption and satisfaction.
- Cost, latency and tool/API failure rates per completed task.

Do not treat model confidence alone as a success metric.

## 8. Scope boundary

Agentic IS is a goal-driven application with an adaptive agent workflow.
The UI, Supervisor, state store, specialist agents and typed API tools work as
one product. Existing Knowledge/Search services and processing engines remain
controlled execution components behind the APIs. The desired outcome is an
agentic user experience and adaptive coordination, with governed execution
and verifiable results.
