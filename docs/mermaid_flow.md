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