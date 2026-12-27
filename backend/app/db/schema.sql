-- =============================================================================
-- LexTrace AI — SQLite + FTS5 Schema (v1)
-- Foreign keys enforced at connection time via PRAGMA foreign_keys = ON.
-- =============================================================================

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'associate' CHECK (role IN ('associate', 'admin')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE,
    csrf_token TEXT NOT NULL,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires_at);

-- Logical legal instrument (e.g., IT Act 2000, DPDP Act 2023)
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    short_code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    doc_type TEXT NOT NULL CHECK (doc_type IN ('act', 'rules', 'amendment', 'notification', 'uploaded')),
    jurisdiction TEXT NOT NULL DEFAULT 'India',
    issuer TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- Specific immutable version / file of a legal document
CREATE TABLE IF NOT EXISTS document_versions (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    version_label TEXT NOT NULL,
    source_url TEXT,
    publication_date TEXT,
    effective_date TEXT,
    applicability_status TEXT NOT NULL CHECK (
        applicability_status IN (
            'ENACTED_COMMENCED',
            'PARTIALLY_COMMENCED',
            'ENACTED_PENDING_COMMENCEMENT',
            'SUPERSEDED',
            'DRAFT',
            'UNVERIFIED_UPLOAD'
        )
    ),
    amendment_notes TEXT,
    file_name TEXT NOT NULL,
    file_path TEXT NOT NULL,
    file_mime TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    sha256_hash TEXT NOT NULL UNIQUE,
    page_count INTEGER,
    is_current INTEGER NOT NULL DEFAULT 1 CHECK (is_current IN (0, 1)),
    parse_status TEXT NOT NULL DEFAULT 'pending' CHECK (parse_status IN ('pending', 'parsed', 'partial', 'failed')),
    parse_warnings_json TEXT NOT NULL DEFAULT '[]',
    uploaded_by TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_doc_versions_doc ON document_versions(document_id);

-- Hierarchical statutory units: part, chapter, section, subsection, rule, schedule, annexure, preamble
CREATE TABLE IF NOT EXISTS sections (
    id TEXT PRIMARY KEY,
    doc_version_id TEXT NOT NULL REFERENCES document_versions(id) ON DELETE CASCADE,
    parent_id TEXT REFERENCES sections(id) ON DELETE CASCADE,
    node_type TEXT NOT NULL CHECK (
        node_type IN ('preamble', 'part', 'chapter', 'section', 'subsection', 'rule', 'subrule', 'schedule', 'document_body')
    ),
    label TEXT NOT NULL,
    canonical_ref TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL,
    page_start INTEGER,
    page_end INTEGER,
    sort_order INTEGER NOT NULL,
    applicability_status TEXT NOT NULL CHECK (
        applicability_status IN (
            'ENACTED_COMMENCED',
            'PARTIALLY_COMMENCED',
            'ENACTED_PENDING_COMMENCEMENT',
            'SUPERSEDED',
            'DRAFT',
            'UNVERIFIED_UPLOAD'
        )
    ),
    effective_date TEXT
);

CREATE INDEX IF NOT EXISTS idx_sections_doc_ver ON sections(doc_version_id);
CREATE INDEX IF NOT EXISTS idx_sections_parent ON sections(parent_id);
CREATE INDEX IF NOT EXISTS idx_sections_canonical ON sections(canonical_ref);
CREATE INDEX IF NOT EXISTS idx_sections_label ON sections(label);

-- Section-boundary-preserving chunks for retrieval & vector embedding mapping
CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    section_id TEXT NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
    doc_version_id TEXT NOT NULL REFERENCES document_versions(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    token_count_est INTEGER NOT NULL,
    embedding_row INTEGER
);

CREATE INDEX IF NOT EXISTS idx_chunks_section ON chunks(section_id);
CREATE INDEX IF NOT EXISTS idx_chunks_doc_ver ON chunks(doc_version_id);

-- Extracted statutory cross-references (e.g., "section 43A", "section 69A")
CREATE TABLE IF NOT EXISTS cross_references (
    id TEXT PRIMARY KEY,
    source_section_id TEXT NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
    target_doc_code TEXT,
    target_ref TEXT NOT NULL,
    target_section_id TEXT REFERENCES sections(id) ON DELETE SET NULL,
    raw_mention TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_xref_source ON cross_references(source_section_id);
CREATE INDEX IF NOT EXISTS idx_xref_target ON cross_references(target_section_id);

-- Full-text search index (SQLite FTS5 with BM25 ranking)
CREATE VIRTUAL TABLE IF NOT EXISTS sections_fts USING fts5(
    section_id UNINDEXED,
    doc_version_id UNINDEXED,
    short_code,
    doc_title,
    canonical_ref,
    title,
    text,
    tokenize = 'porter unicode61'
);

-- Authenticated legal research workspace
CREATE TABLE IF NOT EXISTS matters (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_matters_user ON matters(user_id);

CREATE TABLE IF NOT EXISTS threads (
    id TEXT PRIMARY KEY,
    matter_id TEXT NOT NULL REFERENCES matters(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_threads_matter ON threads(matter_id);
CREATE INDEX IF NOT EXISTS idx_threads_user ON threads(user_id);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    thread_id TEXT NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ok' CHECK (status IN ('ok', 'grounded', 'refused', 'extractive', 'error')),
    refusal_reason TEXT,
    mode_used TEXT,
    model_name TEXT,
    external_llm_used INTEGER NOT NULL DEFAULT 0,
    latency_ms INTEGER,
    request_id TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_thread ON messages(thread_id);

CREATE TABLE IF NOT EXISTS citations (
    id TEXT PRIMARY KEY,
    message_id TEXT NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    section_id TEXT NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
    claim_text TEXT NOT NULL,
    quoted_text TEXT NOT NULL,
    verification_status TEXT NOT NULL CHECK (
        verification_status IN ('verified_exact', 'verified_normalized', 'unverified_support', 'failed', 'closest_unendorsed')
    ),
    verifier_notes TEXT NOT NULL DEFAULT '',
    is_endorsed INTEGER NOT NULL DEFAULT 1 CHECK (is_endorsed IN (0, 1))
);

CREATE INDEX IF NOT EXISTS idx_citations_message ON citations(message_id);

CREATE TABLE IF NOT EXISTS pinned_sections (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    matter_id TEXT REFERENCES matters(id) ON DELETE SET NULL,
    section_id TEXT NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE(user_id, matter_id, section_id)
);

CREATE TABLE IF NOT EXISTS tool_logs (
    id TEXT PRIMARY KEY,
    message_id TEXT REFERENCES messages(id) ON DELETE SET NULL,
    request_id TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    args_json TEXT NOT NULL,
    result_summary TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ok', 'error', 'timeout')),
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tool_logs_req ON tool_logs(request_id);

-- Privacy-safe operational audit logs (no secrets, no raw passwords, no full private legal text)
CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    request_id TEXT NOT NULL,
    user_id TEXT,
    action TEXT NOT NULL,
    resource TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    provider TEXT,
    latency_ms INTEGER,
    tokens_in INTEGER,
    tokens_out INTEGER,
    created_at TEXT NOT NULL
);

-- Persisted evaluation benchmark runs (real executions only)
CREATE TABLE IF NOT EXISTS eval_runs (
    id TEXT PRIMARY KEY,
    dataset_name TEXT NOT NULL,
    mode_used TEXT NOT NULL,
    model_name TEXT,
    total_questions INTEGER NOT NULL,
    citation_accuracy REAL NOT NULL,
    citation_precision REAL NOT NULL,
    citation_recall REAL NOT NULL,
    retrieval_recall REAL NOT NULL,
    refusal_accuracy REAL NOT NULL,
    false_acceptance_rate REAL NOT NULL,
    unsupported_citation_rate REAL NOT NULL,
    avg_latency_ms REAL NOT NULL,
    p95_latency_ms REAL NOT NULL,
    passed INTEGER NOT NULL CHECK (passed IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_results (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES eval_runs(id) ON DELETE CASCADE,
    question_id TEXT NOT NULL,
    question_text TEXT NOT NULL,
    category TEXT NOT NULL,
    expected_refs_json TEXT NOT NULL,
    expected_refusal INTEGER NOT NULL,
    actual_refs_json TEXT NOT NULL,
    actual_refusal INTEGER NOT NULL,
    retrieved_refs_json TEXT NOT NULL,
    citation_hit INTEGER NOT NULL,
    retrieval_hit INTEGER NOT NULL,
    refusal_match INTEGER NOT NULL,
    unsupported_count INTEGER NOT NULL,
    latency_ms INTEGER NOT NULL,
    answer_preview TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT ''
);
