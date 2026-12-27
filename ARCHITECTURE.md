# Architecture — LexTrace AI

LexTrace AI is a **modular monolith** intentionally engineered for correctness, low memory footprint (< 500 MB RAM runtime), reproducibility, and zero unnecessary microservices.

## 1. High-Level System Architecture

```mermaid
flowchart TB
    Browser["Law-Firm Associate Browser"]
    subgraph Web["Frontend (React 19 + TS + Vite + Tailwind v4)"]
        UI["Workspace | Library | Sections | Pinned | Eval | Settings | Logs"]
    end
    subgraph API["Backend (FastAPI + Pydantic v2)"]
        MW["Middleware: Request-ID, Security Headers, CORS, Rate Limit"]
        Auth["Security: Argon2id + HttpOnly Sessions + CSRF"]
        Ingest["Ingestion: Magic-Byte Validator, PyMuPDF, BS4, Section Parser, Chunker"]
        Orch["Bounded Research Orchestrator (max steps, timeout, repair loop)"]
        Tools["Allowlisted Read-Only Tools (7 Pydantic-validated tools)"]
        Hybrid["Hybrid Retriever: Explicit Ref + FTS5 BM25 + BGE ONNX + RRF"]
        Verify["Deterministic Citation & Quote Verifier + Applicability Check"]
        LLM["LLM Adapter: Extractive | Gemini | OpenAI-compat | Ollama"]
        Eval["Evaluation Runner (40-Q + 10-Q Holdout)"]
    end
    subgraph Data["Persistent Storage (data/storage/)"]
        DB[("SQLite 3.49 + FTS5 (WAL)")]
        Vec[("NumPy Vectors (vectors.npy)")]
        Raw[("Original PDF/HTML + SHA-256")]
        Model[("Cached ONNX bge-small-en-v1.5")]
    end

    Browser --> UI --> MW
    MW --> Auth
    MW --> Ingest --> DB
    Ingest --> Raw
    Ingest --> Vec
    MW --> Orch
    Orch --> Tools --> Hybrid
    Hybrid --> DB
    Hybrid --> Vec
    Hybrid --> Model
    Orch --> LLM
    Orch --> Verify --> DB
    MW --> Eval --> Orch
```

## 2. Query-to-Verified-Answer Sequence

```mermaid
sequenceDiagram
    participant U as Associate
    participant A as FastAPI
    participant O as Orchestrator
    participant T as Toolchain
    participant H as Hybrid Retriever
    participant L as LLM Adapter
    participant V as Citation Verifier
    participant DB as SQLite + FTS5

    U->>A: POST /api/threads/{id}/ask (+ Cookie + CSRF)
    A->>A: Auth + CSRF + Rate Limit
    A->>O: run_research(max_iterations=5, timeout=45s)
    O->>O: Prompt-injection check
    O->>T: search_legal_corpus()
    T->>H: Explicit refs + FTS5 BM25 + BGE ONNX -> RRF (k=60)
    H->>DB: Fetch chunks + sections + cross-refs
    T->>T: check_document_applicability() & resolve_cross_reference()
    alt Out-of-scope or nonexistent section
        O-->>A: Refused + unendorsed closest provisions
    else LLM provider configured
        O->>L: Generate StructuredLegalAnswer (<evidence> isolated)
        O->>V: Verify IDs, retrieved membership, quotes, status
        opt Verification failed (1 bounded repair pass)
            O->>L: Repair draft with exact failed checks
            O->>V: Re-verify
        end
    else Offline Extractive Mode
        O->>O: Extract verbatim matching passages
        O->>V: Verify quotes & applicability
    end
    A->>DB: Persist message, citations, tool_logs, audit_logs
    A-->>U: Grounded/Extractive Answer OR Honest Refusal
```

## 3. Data Flow — Document Ingestion Pipeline

```mermaid
flowchart LR
    File["PDF / HTML Upload"] --> Val["Magic-byte, size & filename check"]
    Val --> Hash["SHA-256 checksum & dedup check"]
    Hash --> Save["Preserve immutable original file"]
    Save --> Ext["PyMuPDF (PDF) / BS4 sanitized (HTML)"]
    Ext --> Parse["Hierarchy Parser (Part/Chapter/Section/Rule/Schedule)"]
    Parse --> Chk["Section-boundary-preserving Chunker"]
    Chk --> FTS["SQLite sections + cross_references + FTS5"]
    Chk --> ONNX["Incremental BGE-small ONNX embedding -> vectors.npy"]
```

## 4. Database ER Diagram

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : creates
    USERS ||--o{ MATTERS : owns
    USERS ||--o{ PINNED_SECTIONS : pins
    DOCUMENTS ||--o{ DOCUMENT_VERSIONS : versions
    DOCUMENT_VERSIONS ||--o{ SECTIONS : contains
    SECTIONS ||--o{ CHUNKS : chunks
    SECTIONS ||--o{ CROSS_REFERENCES : links
    MATTERS ||--o{ THREADS : contains
    THREADS ||--o{ MESSAGES : stores
    MESSAGES ||--o{ CITATIONS : cites
    SECTIONS ||--o{ CITATIONS : backs
    MESSAGES ||--o{ TOOL_LOGS : traces
    EVAL_RUNS ||--o{ EVAL_RESULTS : records
```

## 5. Key Architectural Trade-Offs

| Decision | Chosen | Alternative | Why |
|---|---|---|---|
| Embeddings | `fastembed` (`bge-small-en-v1.5` ONNX) | `sentence-transformers` + PyTorch | ~67 MB model & <150 MB RAM, no 2 GB PyTorch dependency, fast CPU inference. |
| Vector Store | Persistent NumPy `.npy` matrix | Qdrant / Chroma / pgvector | Exact cosine similarity over 345 chunks takes <1 ms in 517 KB RAM; zero extra container. |
| Database + Lexical | SQLite 3.49 + FTS5 (BM25) | PostgreSQL + Elasticsearch | Single-file ACID consistency, zero background daemon, ideal for 8 GB laptops. |
| Auth | Argon2id + DB opaque HttpOnly sessions + CSRF | Stateless JWT in `localStorage` | Immediate server-side logout revocation, immune to `localStorage` XSS theft. |
| Verification | Deterministic ID/quote match + bounded repair | Pure LLM self-check | Zero hallucination on section IDs and quotes; 100% reproducible. |
