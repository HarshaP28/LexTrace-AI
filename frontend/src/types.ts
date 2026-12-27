export type ApplicabilityStatus =
  | 'ENACTED_COMMENCED'
  | 'PARTIALLY_COMMENCED'
  | 'ENACTED_PENDING_COMMENCEMENT'
  | 'SUPERSEDED'
  | 'DRAFT'
  | 'UNVERIFIED_UPLOAD'

export interface UserInfo {
  id: string
  email: string
  full_name: string
  role: string
}

export interface CorpusDocument {
  document_id: string
  short_code: string
  title: string
  doc_type: string
  issuer: string
  doc_version_id: string
  version_label: string
  source_url: string | null
  publication_date: string | null
  effective_date: string | null
  applicability_status: ApplicabilityStatus
  amendment_notes: string | null
  sha256_hash: string
  page_count: number | null
  parse_status: string
  parse_warnings: string[]
  unit_count: number
  chunk_count: number
}

export interface SectionSummary {
  id: string
  parent_id: string | null
  node_type: string
  label: string
  canonical_ref: string
  title: string
  page_start: number | null
  page_end: number | null
  sort_order: number
  applicability_status: ApplicabilityStatus
  effective_date: string | null
}

export interface SectionDetail extends SectionSummary {
  short_code: string
  doc_title: string
  issuer: string
  version_label: string
  source_url: string | null
  publication_date: string | null
  sha256_hash: string
  text: string
  cross_references: Array<{
    target_ref: string
    raw_mention: string
    target_section_id: string | null
    target_title: string | null
    target_canonical: string | null
    target_doc_code: string | null
  }>
}

export interface Citation {
  id?: string
  section_id: string
  short_code: string
  doc_title: string
  canonical_ref: string
  title: string
  claim_text: string
  quoted_text: string
  page_start: number | null
  page_end: number | null
  source_url: string | null
  applicability_status: ApplicabilityStatus
  effective_date: string | null
  verification_status:
    | 'verified_exact'
    | 'verified_normalized'
    | 'unverified_support'
    | 'failed'
    | 'closest_unendorsed'
  verifier_notes: string
  is_endorsed: boolean
}

export interface ToolRecord {
  tool_name: string
  args_json: string
  result_summary: string
  duration_ms: number
  status: string
}

export interface Matter {
  id: string
  title: string
  description: string
  thread_count?: number
  pin_count?: number
  created_at: string
  updated_at: string
}

export interface ThreadSummary {
  id: string
  matter_id: string
  title: string
  message_count?: number
  created_at: string
  updated_at: string
}

export interface ThreadMessage {
  id: string
  thread_id: string
  role: 'user' | 'assistant'
  content: string
  status: string
  refusal_reason: string | null
  mode_used: string | null
  model_name: string | null
  external_llm_used: boolean
  latency_ms: number | null
  request_id: string | null
  created_at: string
  citations: Citation[]
}

export interface PinItem {
  id: string
  matter_id: string | null
  matter_title: string | null
  section_id: string
  note: string
  created_at: string
  canonical_ref: string
  title: string
  text: string
  page_start: number | null
  applicability_status: ApplicabilityStatus
  effective_date: string | null
  short_code: string
  doc_title: string
  source_url: string | null
}

export interface EvalRun {
  id?: string
  run_id?: string
  dataset_name: string
  mode_used: string
  model_name: string | null
  total_questions: number
  citation_accuracy: number
  citation_precision: number
  citation_recall: number
  retrieval_recall: number
  refusal_accuracy: number
  false_acceptance_rate: number
  unsupported_citation_rate: number
  avg_latency_ms: number
  p95_latency_ms: number
  passed: boolean
  created_at: string
}

export interface EvalResultRow {
  question_id: string
  question_text: string
  category: string
  expected_refs: string[]
  expected_refusal: boolean
  actual_refs: string[]
  actual_refusal: boolean
  retrieved_refs: string[]
  citation_hit: number
  retrieval_hit: number
  refusal_match: number
  unsupported_count: number
  latency_ms: number
  answer_preview: string
  notes: string
}

export interface SystemStatus {
  environment: string
  database: { ok: boolean; detail: string }
  embeddings: { enabled: boolean; model: string; index_ready: boolean; indexed_chunks: number }
  llm: {
    configured_provider: string
    active_model: string | null
    available: boolean
    detail: string
    external_provider: boolean
    disclosure: string
  }
  agent_limits: { max_iterations: number; timeout_seconds: number; retrieval_top_k: number; rrf_k: number }
}

export interface LogsResponse {
  summary: {
    total_requests: number
    avg_latency_ms: number
    max_latency_ms: number
    refused_count: number
    total_tokens_in: number
    total_tokens_out: number
  }
  audit_logs: Array<{
    id: string
    request_id: string
    action: string
    status: string
    provider: string | null
    latency_ms: number | null
    tokens_in: number | null
    tokens_out: number | null
    created_at: string
  }>
  tool_logs: Array<{
    id: string
    request_id: string
    tool_name: string
    result_summary: string
    duration_ms: number
    status: string
    created_at: string
  }>
}
