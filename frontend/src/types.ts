export type ApplicabilityStatus =
  | 'ENACTED_COMMENCED'
  | 'PARTIALLY_COMMENCED'
  | 'ENACTED_PENDING_COMMENCEMENT'
  | 'SUPERSEDED'
  | 'DRAFT'
  | 'UNVERIFIED_UPLOAD'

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

export interface Citation {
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

export interface ResearchResponse {
  request_id: string
  question: string
  answer: string
  status: 'ok' | 'grounded' | 'refused' | 'extractive' | 'error'
  refusal_reason: string | null
  mode_used: string
  model_name: string | null
  external_llm_used: boolean
  latency_ms: number
  citations: Citation[]
  retrieval_diagnostics: {
    explicit_section_refs: string[]
    explicit_rule_refs: string[]
    doc_hints: string[]
    explicit_found_count: number
    fts_count: number
    retrieval_mode: string
  }
}

export interface SectionDetail {
  id: string
  short_code: string
  doc_title: string
  issuer: string
  version_label: string
  source_url: string | null
  publication_date: string | null
  sha256_hash: string
  canonical_ref: string
  title: string
  text: string
  page_start: number | null
  page_end: number | null
  applicability_status: ApplicabilityStatus
  effective_date: string | null
  cross_references: Array<{
    target_ref: string
    raw_mention: string
    target_section_id: string | null
    target_title: string | null
    target_canonical: string | null
    target_doc_code: string | null
  }>
}
