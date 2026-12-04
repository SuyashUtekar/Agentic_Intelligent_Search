# Intelligent Search — Current Implementation and Technical Context
## Knowledge-Transfer Document for AI Agents and Engineering Teams

**Purpose:** Explain what Intelligent Search is, its current two-module structure, previously described implementation flows, supporting components and unresolved technical details.  
**Status:** Consolidated from project information shared in prior discussions; not a source-code audit.  
**Last consolidated:** 4 December 2026.

---

# 1. Instructions to an AI Agent Reading This Document

You are assisting with the user's existing **Intelligent Search** application. Follow these rules:

1. Intelligent Search has exactly **two primary business modules: Knowledge and Search**.
2. Resource Service, Vector Service, Job Tracker, Kafka processors, MinIO and Elasticsearch are supporting services, processors or infrastructure—not additional top-level business modules.
3. Distinguish previously described/current functionality from proposals and future enhancements. Do not silently present a proposal as implemented.
4. This document is based on prior discussions, not repository inspection. Do not claim that every described component is deployed, production-ready or complete.
5. Treat items marked **Needs confirmation** as unresolved. Ask the user or inspect the current source/configuration before making dependent implementation decisions.
6. Do not invent API paths, DB columns, Kafka topics, processor order or payload fields. Ask for source code, DDL, OpenAPI specifications or sample payloads when exact contracts matter.
7. The user has previously stated that spaCy is prohibited/blacklisted in their organization, GitHub access is blocked, NLTK is preferred for sentence segmentation, and in-house solutions are preferred. Reconfirm if the environment or policies may have changed.
8. A separate document, **Agentic Intelligent Search — Complete Detailed Implementation Plan**, describes a proposed future seven-agent architecture. Do not describe those agents as currently implemented unless the user confirms they have been built.

### Status terminology

- **Previously described:** Discussed by the user as part of the platform or its design.
- **Design detail:** A specified design, not necessarily verified as deployed.
- **Under evaluation:** Being assessed or tested.
- **Needs confirmation:** Incomplete, conflicting or potentially outdated information.

# 2. What Is Intelligent Search?

Intelligent Search is an enterprise application for creating searchable knowledge from source documents and retrieving relevant information from that knowledge. It supports document ingestion, processing, knowledge preparation, indexing, search configuration and information retrieval for intelligent-search and RAG-style use cases.

It has exactly two primary modules:

1. **Knowledge Module** — prepares and manages searchable knowledge.
2. **Search Module** — retrieves relevant documents and content in response to user queries.

```text
Source Documents
      |
      v
KNOWLEDGE MODULE
Upload -> Extract -> Chunk -> Optional Embedding
      -> Validate / Maker-Checker -> Knowledge Ready
      |
      v
Searchable Knowledge / Index
      |
      v
SEARCH MODULE
Search Configuration -> Query -> Retrieval
      -> Lexical / Semantic / Hybrid / Custom
      -> Results
```

# 3. Primary Module 1 — Knowledge

## 3.1 Purpose and responsibilities

The Knowledge Module is responsible for:

- File upload and resource management.
- Knowledge creation.
- Document extraction configuration and processing.
- Chunking strategy selection and configuration.
- Optional embedding generation.
- Processing job creation and tracking.
- Maker-checker validation/approval.
- Knowledge management.

## 3.2 Previously described Knowledge creation UI flow

The user-facing flow has been described as three configuration pages/steps.

### Page 1 — File selection and page ranges

- Upload PDF files.
- Select uploaded file IDs for the knowledge.
- Specify page ranges where applicable.
- Provide knowledge-level information such as knowledge name.

A previous design distinguished UI uploads from internal file handling: UI upload was intended to allow PDFs only, while internal service calls could support PDF, Word and text files. **Needs confirmation:** verify that this restriction and supported internal file types remain current.

### Page 2 — Extraction and embedding configuration

Previously discussed extraction options:

- Headers
- Footers
- Footnotes
- Hyperlinks
- Images
- Tables

The user can also specify whether embeddings should be generated and, if enabled, the embedding model ID. Confirm the exact current UI/API options.

### Page 3 — Chunking configuration

The user selects a chunking strategy and supplies its strategy-specific parameters.

| # | Strategy | Previously discussed parameters |
|---:|---|---|
| 1 | Fixed Character | `chunk_size` in characters |
| 2 | Fixed Token | `tokenizer_types` (BERT and NLTK), `chunk_size` in tokens |
| 3 | Recursive Character | `chunk_size`, `separators` |
| 4 | Sliding Window | `window_size`, `chunk_size`, `skip_redundant_end` |
| 5 | Paragraph | `gap_size` |
| 6 | Section-wise | No user-configurable parameters previously listed |
| 7 | Cross-Document Topic Aligned (CDTA) | No user-configurable parameters previously listed |
| 8 | Entity-Based Chunking | No user-configurable parameters previously listed |

Use the current strategy schemas/API as the source of truth for exact parameter names, types, defaults and validation rules.

## 3.3 Intended Knowledge output

The intended result is a searchable knowledge representation consisting of processed document content, chunks, metadata and optionally embeddings. The processing lifecycle is tracked through jobs and processor statuses.

**Needs confirmation:** At what exact point is knowledge considered searchable—after chunking, embedding, checker approval, vector/index consolidation, or another stage?

# 4. File and Resource Handling

## 4.1 Resource Service

A FastAPI-based Resource Service has been described. Its responsibilities include:

- Upload, download, list and delete files.
- Record file/resource metadata.
- Store uploaded files in MinIO.
- Record file information in Oracle Database.
- Support resource/job status updates.

### Previously described upload sequence

```mermaid
sequenceDiagram
    participant UI as User Interface
    participant API as Resource Service (FastAPI)
    participant Storage as MinIO
    participant DB as Oracle Database
    UI->>API: Upload file
    API->>API: Validate file and request
    API->>Storage: Store file
    Storage-->>API: Object reference
    API->>DB: Insert file/resource metadata
    DB-->>API: File/resource ID
    API-->>UI: Upload result and file ID
```

The exact transaction and rollback behaviour between MinIO and Oracle must be confirmed from the current implementation.

## 4.2 Storage responsibilities

| Technology | Previously described responsibility |
|---|---|
| MinIO | Binary source files and generated artifacts |
| Oracle Database | File/resource metadata, knowledge metadata, configurations and job tracking |

## 4.3 Previously discussed Resource Service tables

Previously discussed table names include `IS_DOC`, `IS_TYPE_MASTER` and `IS_JOB`. These are not a complete or verified current database inventory. Obtain actual DDL before generating migrations or ORM models.

# 5. Document Extraction

## 5.1 PDFLens-based extraction flow

PDFLens has been described as the extraction component used in the document-processing flow and as the baseline for a replacement evaluation.

The input is a PDF plus extraction options such as headers, footers, footnotes, hyperlinks, images and tables.

The previously described output is a ZIP archive containing:

1. A DOCX representation of the PDF.
2. An images/screenshots folder.
3. A table snapshots folder.
4. A metadata JSON file containing page-wise content and extraction details.

The metadata JSON was described as containing page-level body text, headers, footers, footnotes, hyperlinks, image details, table details and page numbers. Downstream stages consume the extracted DOCX and metadata/artifacts.

## 5.2 Docling evaluation

The user has been evaluating Docling as a possible PDFLens replacement. The objective is to determine whether Docling can replace PDFLens without degrading features, especially PDF layout preservation and metadata extraction.

Previously identified areas requiring attention:

- Header and footer detection.
- Layout preservation.
- Page-level metadata.
- Tables and image extraction.
- Feature parity with the PDFLens ZIP output.

The user reported header/footer detection issues and a Python import error involving a Docling document module.

**Status:** Docling is an option under evaluation in the information available here. Do not claim that it has replaced PDFLens in production unless confirmed.

## 5.3 Extraction output contract

Downstream processing needs a stable representation for extracted content, page-level content, source file/page references, headers/footers/footnotes where extracted, hyperlinks, table artifacts/metadata, image artifacts/metadata and extraction warnings/errors. The exact current JSON schema and ZIP layout must come from a real extraction output or source code.

# 6. Chunking

## 6.1 Purpose

Chunking converts extracted document content into smaller units suitable for indexing and retrieval. The eight strategies are listed in Section 3.2.

## 6.2 Entity-Based Chunking

A generalized entity-driven chunking approach has been developed/discussed for RBI-centric documents and RAG/search use cases. The previously described pipeline is:

1. Extract text.
2. Clean text.
3. Perform sentence segmentation.
4. Detect entities using GLiNER.
5. Normalize and deduplicate entities.
6. Resolve acronyms.
7. Resolve aliases and synonyms.
8. Build a canonical entity map.
9. Perform coreference resolution using FastCoref (`FCoref`).
10. Map resolved entity clusters to sentences.
11. Generate entity-centric chunks.

Additional context:

- GLiNER was used/discussed for flexible/custom entity extraction.
- A public model discussed was `gliner-community/gliner_medium-v2.5`; an internal fine-tuned model path was also shared.
- FastCoref/FCoref was used/discussed for coreference resolution.
- NLTK was preferred for sentence segmentation.
- spaCy was stated to be prohibited/blacklisted in the organization.

Do not assume every step is present in every chunking strategy. This pipeline describes the entity-driven approach.

## 6.3 CDTA

Cross-Document Topic Aligned (CDTA) is one of the eight discussed strategies. The user has separately worked on LLM-based judge/evaluation applications for CDTA and other chunking approaches. Do not assume CDTA is executed identically to the other strategies. Confirm its current implementation and processing contract.

## 6.4 Chunk output information

Downstream components need to retain chunk ID, knowledge/document ID, source file ID, chunk text, chunk order/position, source page reference(s), strategy ID/configuration and retrieval metadata. This is a recommended output contract, not a claim that every field is currently persisted. Confirm the actual chunk schema.

# 7. Embedding Generation

Embedding generation has been described as optional during Knowledge creation. The user can specify whether embeddings should be generated and, if enabled, the embedding model ID.

Models discussed include:

- `all-mpnet-base-v2`
- all-MiniLM variants
- BGE-M3

A previously shared internal path was:

```text
/sharedfolder/models/huggingface_models/all-mpnet-base-v2
```

Model versions and paths may have changed; use the active model registry/configuration as the source of truth.

Embedding responsibilities include generating vectors for eligible chunks when enabled, retaining model identity/dimensions, ensuring vector-index compatibility and handling failed/incomplete embedding generation. The system must distinguish lexical-only knowledge from knowledge with vector embeddings.

Embedding generation is handled by a dedicated fifth Kafka processor, the **Embedding Processor**. It is conditionally invoked according to the knowledge-level `is_embedding` flag: when `is_embedding=True`, the workflow proceeds to embedding generation; when `is_embedding=False`, embedding generation is skipped. The precise downstream completion/indexing behaviour for the false branch should follow the implementation's current contract.

# 8. Knowledge Processing and Kafka Architecture

Knowledge creation uses **five Kafka processors**. Their orchestration starts after the Knowledge API creates the knowledge and initiates the processing workflow.

## 8.1 Confirmed processor sequence

1. **Knowledge API** — receives the knowledge creation request, creates the knowledge and initiates the processing workflow.
2. **Data Extractor** — starts the extraction stage and invokes the external PDFLens service.
3. **External PDFLens service** — extracts the source PDF content and produces the extraction outputs/artifacts described in Section 5. PDFLens is an external service, not one of the five Kafka processors.
4. **Chunking Processor** and **Visual Intelligence Processor** — run in parallel after extraction is available.
5. **Data Consolidator** — runs after both parallel processing branches have completed and consolidates their outputs.
6. **Embedding Processor** — the next stage is conditional on the knowledge's `is_embedding` setting. If `is_embedding=True`, embedding generation is performed. If `is_embedding=False`, the embedding stage is skipped.

The five Kafka processors are therefore:

1. Data Extractor
2. Chunking Processor
3. Visual Intelligence Processor
4. Data Consolidator
5. Embedding Processor

The Knowledge API and external PDFLens service are workflow components, but are not included in this count of five Kafka processors.

## 8.2 Processor responsibilities

### Data Extractor

- Receives/handles the extraction task initiated by Knowledge creation.
- Calls the external PDFLens service.
- Makes PDFLens extraction outputs available to downstream processors.
- Previously described outputs include a DOCX representation, page-wise metadata JSON, image assets/screenshots and table snapshots, stored/managed through the described MinIO-based artifact flow.

### Chunking Processor

- Runs in parallel with the Visual Intelligence Processor after extraction.
- Retrieves the extracted document/content required for chunking.
- Executes the selected chunking strategy and its parameters.
- Produces chunks and associated metadata for consolidation.

### Visual Intelligence Processor

- Runs in parallel with the Chunking Processor after extraction.
- Processes the visual-content branch of the extracted document.
- Exact model/library details, output schema and full internal responsibilities are not specified here; do not invent them.

### Data Consolidator

- Waits for the Chunking Processor and Visual Intelligence Processor branches to complete.
- Consolidates the outputs from those parallel branches.
- A previously described responsibility is consolidating document/chunk outputs and preparing/inserting content into the search store when the required document-processing outputs are available. Confirm exact persistence and indexing behaviour against implementation.

### Embedding Processor

- Is the fifth Kafka processor and follows Data Consolidator in the described sequence.
- Runs only when `is_embedding=True`.
- Generates embeddings for eligible consolidated content using the configured embedding model.
- When `is_embedding=False`, embedding generation is bypassed. The knowledge should remain usable through the non-vector/lexical path, subject to the platform's indexing implementation.

## 8.3 Confirmed high-level orchestration diagram

```mermaid
flowchart TD
    A[Knowledge API: Create Knowledge] --> B[Data Extractor]
    B --> C[External PDFLens Service]
    C --> D[Extracted content and artifacts available]
    D --> E[Chunking Processor]
    D --> F[Visual Intelligence Processor]
    E --> G[Data Consolidator]
    F --> G
    G --> H{is_embedding?}
    H -->|True| I[Embedding Processor]
    H -->|False| J[Skip embedding stage]
```

**Execution semantics:** Chunking and Visual Intelligence are parallel branches. Data Consolidator is downstream of both branches. The Embedding Processor is conditionally executed after consolidation based on `is_embedding`. This is the user-confirmed logical sequence; exact Kafka topic names, event payloads, retry policies, failure handling and final knowledge-ready transition still require source/configuration evidence.

## 8.4 Job and processor status

The user previously described job tracking for the overall job and individual processors. Previously shared status values:

| Status | Numeric value |
|---|---:|
| `not_started` | 1 |
| `in_progress` | 2 |
| `success` | 3 |
| `failed` | 4 |

Confirm whether these enums/numeric values remain current. Distinguish overall knowledge/job status, individual processor status, per-document status (if applicable) and final knowledge readiness/approval status. Do not assume they share one status column.

# 9. Knowledge Approval / Maker-Checker

A maker-checker flow has been discussed for Knowledge creation. Its purpose is to allow generated chunks/knowledge to be checked and approved after processing. Embedding options and approval were part of the Knowledge workflow discussions.

The exact sequence needs confirmation:

- Does checking happen after chunking?
- Does it happen after visual processing and consolidation?
- Does it happen before or after embedding generation?
- Does approval apply to chunks, complete knowledge, or both?
- Is checking performed by a human, a validation service, or both?
- What happens to rejected chunks/knowledge?

The separate future agentic plan proposes a Checker Agent to replace routine maker-checker validation under policy. That proposal is not evidence that an autonomous Checker Agent exists in the current implementation.

# 10. Primary Module 2 — Search

## 10.1 Purpose

The Search Module lets users configure and execute retrieval over knowledge created by the Knowledge Module.

Previously described capabilities:

- Lexical search.
- Semantic search.
- Hybrid search.
- Custom Query.
- Search configuration management.
- Search result retrieval.

## 10.2 Search configuration workflow

Previously described UI flow:

1. Select a `knowledge_id` (associated with/containing the `index_name`).
2. Provide `search_name`.
3. Provide `search_description`.
4. Configure `match_count`.
5. Select a query type based on embedding availability.
6. Configure query-type-specific fields.
7. Save the search configuration.

### Query type availability

| `embeddings_present` | Query types |
|---|---|
| `true` | Lexical, Semantic, Hybrid, Custom Query |
| `false` | Lexical, Custom Query |

### Query-type fields previously discussed

| Query type | Fields |
|---|---|
| Lexical | `match_count`, text field to search, return fields |
| Semantic | `match_count`, embedding field to search, return fields, threshold |
| Hybrid | Both lexical and semantic field configuration |
| Custom Query | Custom query definition/payload; exact current fields need confirmation |

Check the active UI and API schema for exact labels and field names.

## 10.3 Search configuration APIs

Previously discussed:

- A GET Knowledge Params API returning knowledge parameters and index mapping.
- Save Search Config request schema.
- Update Search Config request schema.
- Oracle DB persistence for search configuration.
- Pydantic models named `SaveSearchConfigRequest` and `UpdateSearchConfigRequest`, using `ConfigDict`.

**Needs confirmation:** Exact endpoint paths, HTTP methods, request/response models and table names must be taken from current source/DDL. They are not reconstructed here.

# 11. Vector Service and Retrieval

## 11.1 Vector Service

A Vector Service API has been described for querying Elasticsearch indices. Previously described methods:

- BM25 for lexical retrieval.
- KNN for vector/semantic retrieval.
- RRF (Reciprocal Rank Fusion) for hybrid retrieval.

## 11.2 Previously discussed query endpoints

```text
GET  /api/v1/index/query/
POST /api/v1/index/query/
```

Previously described purposes:

- `GET /api/v1/index/query/`: query/count-related operation; exact response contract needs confirmation.
- `POST /api/v1/index/query/`: execute a query using BM25, KNN or RRF.

Previously discussed payload fields:

- `index_name`
- `search_method`
- `search_queries` (dictionary)
- `vector_queries` (dictionary)

These are not necessarily the complete current payload schemas. Use current OpenAPI documentation or Pydantic models for exact details.

## 11.3 Retrieval methods

| Method | Purpose |
|---|---|
| Lexical / BM25 | Match query terms against indexed text using lexical relevance |
| Semantic / KNN | Retrieve vector-nearest chunks using embeddings |
| Hybrid / RRF | Combine lexical and vector result rankings |
| Custom Query | Execute a supported configured query |

Semantic retrieval requires compatible embeddings and vector fields. Lexical retrieval can operate without embeddings. Hybrid retrieval requires both channels to be available and configured.

## 11.4 Search result provenance

Search results should retain sufficient metadata to identify the knowledge/index, source document, returned chunk, source page reference(s), ranking/relevance information and configured return fields. This is the expected provenance requirement; confirm the exact current response schema before implementing clients or tools.

# 12. Previously Discussed Technical Stack and Constraints

| Area | Technology/detail | Context |
|---|---|---|
| API framework | FastAPI | Used/discussed for Resource Service and APIs |
| Metadata database | Oracle Database | Metadata, configuration and jobs |
| Object storage | MinIO | Source and generated files |
| Messaging | Kafka | Asynchronous processors |
| Search/vector engine | Elasticsearch | BM25, KNN and RRF |
| PDF extraction | PDFLens | Previously described extraction baseline/component |
| PDF extraction alternative | Docling | Under evaluation as PDFLens replacement |
| NER | GLiNER | Entity-driven chunking |
| Coreference | FastCoref / FCoref | Entity-driven chunking |
| Sentence segmentation | NLTK preferred | Organizational constraint/preference |
| Embeddings | `all-mpnet-base-v2` and other candidates | Used/evaluated in prior discussions |

## 12.1 Organizational constraints

Previously stated:

- spaCy is banned/blacklisted in the organization.
- GitHub access is blocked.
- NLTK is preferred for sentence segmentation.
- In-house solutions are preferred.

Reconfirm if the environment or policies have changed.

## 12.2 Previously shared internal model paths

These paths appeared in prior discussions. They are historical references and must not be assumed to exist in a new environment.

```text
M_NLTK_PATH=/sharedfolder/essential_libs/nltk_data
M_SAT_MODEL_PATH=/sharedfolder/models/huggingface_models/Sat-121-sm
M_EMBED_MODEL_PATH=/sharedfolder/models/huggingface_models/all-mpnet-base-v2
M_GLINER_MODEL_PATH=/sharedfolder/models/rebit-finetuned/gliner_medium-v2.1
M_DEBERTA_MODEL_PATH=/sharedfolder/models/huggingface_models/deberta-v3-base/
M_XLM_ROBERTA_MODEL_PATH=/sharedfolder/models/huggingface_models/xlm-roberta-base/
M_FCOREF_MODEL_PATH=/sharedfolder/models/huggingface_models/FCoref
```

A spaCy model path was also previously mentioned, but spaCy is stated to be prohibited. Do not recommend it unless the restriction is explicitly confirmed to have changed.

# 13. Conceptual End-to-End Platform Flow

This diagram consolidates previously discussed Knowledge and Search responsibilities. The ordering of visual processing, embedding, consolidation and checker approval is illustrative and must be verified.

```mermaid
flowchart TB
    subgraph KNOWLEDGE[KNOWLEDGE MODULE]
        A[Upload source files]
        B[Resource Service]
        C[Store files in MinIO]
        D[Store metadata in Oracle]
        E[Create Knowledge and Job]
        F[Data Extraction]
        G[Chunking]
        H[Visual Intelligence]
        I[Optional Embedding]
        J[Consolidation and Index Preparation]
        K[Maker-Checker / Validation]
        L[Knowledge Ready]
        A --> B --> C
        B --> D
        D --> E --> F
        F --> G
        F --> H
        G --> I
        H --> J
        I --> J
        J --> K --> L
    end
    subgraph SEARCH[SEARCH MODULE]
        M[Select Knowledge]
        N[Create Search Configuration]
        O[Select Query Type]
        P[Submit Search Query]
        Q[Vector Service]
        R[BM25 / KNN / RRF / Custom]
        S[Return Search Results]
        M --> N --> O --> P --> Q --> R --> S
    end
    L --> M
```

# 14. Known, Under Evaluation and Unconfirmed Areas

| Area | Information from prior discussions | Qualification |
|---|---|---|
| Top-level modules | Knowledge and Search | Two-module structure confirmed |
| Knowledge workflow | Upload, extraction, chunking, optional embeddings, jobs and approval | Exact current UI/API flow needs source verification |
| Search workflow | Search config and lexical/semantic/hybrid/custom retrieval | Exact endpoint contracts need source verification |
| File storage | MinIO | Bucket/object naming not documented here |
| Metadata/jobs | Oracle | Full schema/DDL not included |
| Async processing | Five Kafka processors with confirmed logical sequence and parallel branches | Exact Kafka topics, payloads and failure/retry contracts need current source |
| Extraction | PDFLens output structure described | Current deployment/version needs confirmation |
| Docling | Evaluated as replacement | Do not call it production replacement without confirmation |
| Chunking | Eight strategies discussed | Exact implementation and parameter schemas need current source |
| Entity chunking | GLiNER + FastCoref pipeline described | Confirm deployed model versions |
| Embeddings | Optional; model ID selected | Exact processor boundary/current model catalogue needs confirmation |
| Maker-checker | Discussed for chunk/knowledge approval | Exact sequence and current automation need confirmation |
| Vector retrieval | Elasticsearch BM25, KNN and RRF | Exact mapping/API contract needs current source |
| Agentic architecture | Seven logical agents proposed separately | Future target, not current implementation |

# 15. Open Questions Required to Verify Current State

The following items were incomplete or inconsistent in previous discussions. Ask the user or inspect current source/configuration before relying on them.

## 15.1 Kafka processor sequence — confirmed at logical level

The user confirmed five Kafka processors and the following orchestration:

- Knowledge API creates the knowledge and initiates processing.
- Data Extractor invokes the external PDFLens service.
- After extraction, Chunking Processor and Visual Intelligence Processor execute in parallel.
- Data Consolidator runs after both parallel branches.
- Embedding Processor follows consolidation only when `is_embedding=True`; otherwise embedding is skipped.

The five Kafka processors are Data Extractor, Chunking Processor, Visual Intelligence Processor, Data Consolidator and Embedding Processor. Knowledge API and external PDFLens are not counted as Kafka processors.

Still obtain implementation evidence for exact Kafka topic names, message schemas, fan-in/completion coordination, retry/failure handling, and the final searchable/ready transition. Do not re-open the processor count/order as an unresolved question unless new implementation evidence conflicts with this confirmation.

## 15.2 Extraction component status

Confirm:
- Is PDFLens still active?
- Is Docling only under evaluation, or has it replaced PDFLens in any environment?
- Does the extractor still return DOCX, image folder, table snapshots and page-wise metadata JSON?

## 15.3 Checker/maker-checker sequence

Confirm:
- Is maker-checker manual, automated or a combination?
- Is checking performed on chunks, complete knowledge or both?
- Does checking happen before or after embedding?
- What are the actual approval, rejection and rework states?

## 15.4 Knowledge readiness and indexing

Confirm:
- At what exact stage is knowledge ready?
- Does consolidation insert chunks into Elasticsearch directly?
- Are lexical and vector indexes created together or separately?
- What happens when embeddings are disabled?

## 15.5 Visual Intelligence Processor

Confirm:
- What exact work does it perform?
- Does it process images, tables or both?
- What model/library does it use?
- What outputs does it store and where?
- Does it run in parallel with chunking or only after extraction?

## 15.6 Search APIs and configuration schema

Confirm:
- Exact Search API routes and methods.
- Exact save/update search configuration endpoint paths.
- Exact Oracle table names for search configuration.
- Exact request/response schemas.
- Custom query support and validation rules.

## 15.7 Implementation status

For each component, identify whether it is:
- Implemented and running.
- Implemented but not deployed.
- Under development.
- Under evaluation.
- Planned but not started.

# 16. Guidance for Future AI Agents

When asked to implement a feature:

1. Identify whether it belongs to Knowledge or Search.
2. Understand the existing flow before proposing a change.
3. Reuse existing APIs, processors, schemas and infrastructure when appropriate.
4. Ask for current source code, DDL, OpenAPI documents or sample payloads when exact contracts are needed.
5. Do not fabricate endpoint names, database columns, Kafka topics or processor order.
6. Preserve job and processor tracking conventions.
7. Preserve source-document and page-level provenance.
8. Consider both embedding-enabled and embedding-disabled knowledge.
9. Consider supported chunking strategies and strategy-specific parameters.
10. Enforce access control and project/realm boundaries.
11. Do not introduce spaCy or GitHub-dependent solutions without confirmation that constraints have changed.
12. Clearly label proposals as proposals.
13. Keep the two-module architecture intact.
14. Treat the seven-agent design as a future target unless implementation is confirmed.

# 17. Short System Context for Another AI Agent

> Intelligent Search is an enterprise application with exactly two primary modules: Knowledge and Search.
>
> The Knowledge Module handles source-file upload and resource management, knowledge creation, document extraction, chunking, optional embedding generation, processing jobs, maker-checker/validation and knowledge management. Its previously discussed chunking strategies are Fixed Character, Fixed Token, Recursive Character, Sliding Window, Paragraph, Section-wise, Cross-Document Topic Aligned (CDTA) and Entity-Based Chunking. Entity-driven chunking has used GLiNER for entity extraction and FastCoref/FCoref for coreference resolution, with NLTK preferred for sentence segmentation.
>
> The Search Module handles search configuration and query execution. Previously described retrieval methods are Lexical/BM25, Semantic/KNN, Hybrid/RRF and Custom Query. Search configuration is associated with a knowledge ID/index and includes settings such as search name, description, match count, query type and type-specific fields. Semantic and Hybrid options depend on embeddings being available.
>
> Previously described infrastructure includes FastAPI services, Oracle for metadata/configuration/job tracking, MinIO for files/artifacts, Kafka for asynchronous processors and Elasticsearch for retrieval. The five Kafka processors are Data Extractor, Chunking Processor, Visual Intelligence Processor, Data Consolidator and Embedding Processor. Knowledge API creates the knowledge; Data Extractor invokes external PDFLens; Chunking and Visual Intelligence run in parallel; Data Consolidator follows both; Embedding Processor runs after consolidation only when `is_embedding=True`. PDFLens outputs have been described as a DOCX, image assets, table snapshots and page-wise metadata JSON. Docling has been evaluated as a possible replacement; do not assume it has replaced PDFLens.
>
> Exact Kafka topic names, message schemas, failure/retry contracts, visual-processing internals, checker timing, knowledge publication stage and exact API/DB schemas remain to be verified from source/configuration. Do not ask again for the already-confirmed logical processor count/order unless new evidence conflicts.
>
> The user's organization has previously prohibited spaCy and blocked GitHub access; NLTK is preferred and in-house solutions are preferred. Reconfirm these constraints if necessary.
>
> A separate seven-agent architecture has been proposed as a future agentic enhancement. Do not describe those agents as currently implemented unless the user confirms that they have been built.

# Appendix A — Terminology

| Term | Meaning |
|---|---|
| Knowledge | Managed collection of processed source content made searchable |
| Knowledge creation | Workflow that processes selected files into searchable knowledge |
| Resource Service | File/resource API component supporting Knowledge |
| Extraction | Conversion of source documents into structured text and artifacts |
| Chunk | Segment of extracted content used for retrieval |
| Embedding | Vector representation of text for semantic retrieval |
| BM25 | Lexical retrieval method |
| KNN | Vector nearest-neighbour retrieval |
| RRF | Reciprocal Rank Fusion for combining rankings |
| Knowledge ID | Identifier for a created knowledge collection |
| Index name | Elasticsearch index associated with searchable knowledge |
| Maker-checker | Validation/approval workflow for processed knowledge |
| CDTA | Cross-Document Topic Aligned chunking |
| Entity-Based Chunking | Chunking content around detected and resolved entities |

# Appendix B — Source-of-Truth Artifacts to Attach

For a fully verified technical handoff, provide these artifacts when available:

1. Current architecture diagram.
2. Knowledge creation API OpenAPI/Swagger export.
3. Search API OpenAPI/Swagger export.
4. Resource Service API specification.
5. Oracle DDL for Knowledge, Resource, Job and Search configuration tables.
6. Kafka topic and consumer/processor configuration.
7. Processor sequence diagram.
8. Sample PDFLens extraction ZIP and metadata JSON.
9. Sample chunking output for each supported strategy.
10. Elasticsearch index mappings and sample documents.
11. Sample BM25, KNN and RRF search requests/responses.
12. Current maker-checker workflow/status definitions.
13. Deployment/environment configuration with secrets removed.

Treat these artifacts as authoritative over inferred details in this handoff document.
