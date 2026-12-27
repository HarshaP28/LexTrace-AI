import { useEffect, useState, FormEvent } from 'react'
import {
  BookOpen,
  CheckCircle2,
  ExternalLink,
  FileText,
  Scale,
  Search,
  ShieldAlert,
  ShieldCheck,
  AlertTriangle,
  Clock,
  ChevronRight,
  Loader2,
  X,
} from 'lucide-react'
import type { ApplicabilityStatus, CorpusDocument, ResearchResponse, SectionDetail } from './types'

const SAMPLE_QUESTIONS = [
  'What does Section 43A of the IT Act, 2000 provide for failure to protect data?',
  'When does Rule 4 vs Rule 7 of the DPDP Rules, 2025 come into force?',
  'What is intermediary safe harbour under Section 79 of the IT Act?',
  'What are the due diligence obligations under Rule 3 of IT Rules, 2021?',
  'What is the penalty for cyber breach under Section 999 of the IT Act?',
  'Does GDPR Article 17 apply to Indian banks?',
]

function applicabilityBadge(status: ApplicabilityStatus) {
  switch (status) {
    case 'ENACTED_COMMENCED':
      return { label: 'Commenced', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' }
    case 'PARTIALLY_COMMENCED':
      return { label: 'Partially Commenced', cls: 'bg-amber-50 text-amber-800 border-amber-200' }
    case 'ENACTED_PENDING_COMMENCEMENT':
      return { label: 'Pending Commencement', cls: 'bg-orange-50 text-orange-800 border-orange-200' }
    case 'DRAFT':
      return { label: 'Draft — Not Enforceable', cls: 'bg-rose-50 text-rose-800 border-rose-200' }
    case 'SUPERSEDED':
      return { label: 'Superseded', cls: 'bg-slate-100 text-slate-700 border-slate-300' }
    default:
      return { label: 'Unverified Upload', cls: 'bg-slate-100 text-slate-700 border-slate-300' }
  }
}

export default function App() {
  const [docs, setDocs] = useState<CorpusDocument[]>([])
  const [docsError, setDocsError] = useState<string | null>(null)
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<ResearchResponse | null>(null)
  const [activeSection, setActiveSection] = useState<SectionDetail | null>(null)
  const [sectionLoading, setSectionLoading] = useState(false)

  useEffect(() => {
    fetch('/api/documents')
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`)
        return r.json()
      })
      .then((data) => setDocs(data.documents ?? []))
      .catch((e: Error) => setDocsError(`Unable to load legal corpus: ${e.message}`))
  }, [])

  async function runQuery(q: string) {
    const trimmed = q.trim()
    if (trimmed.length < 3) return
    setLoading(true)
    setError(null)
    setActiveSection(null)
    try {
      const resp = await fetch('/api/research/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: trimmed, top_k: 8 }),
      })
      const data = await resp.json()
      if (!resp.ok) throw new Error(data.message || `Request failed (${resp.status})`)
      setResult(data as ResearchResponse)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Research request failed.')
    } finally {
      setLoading(false)
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault()
    void runQuery(question)
  }

  async function openSection(sectionId: string) {
    setSectionLoading(true)
    try {
      const resp = await fetch(`/api/sections/${encodeURIComponent(sectionId)}`)
      if (!resp.ok) throw new Error(`Section lookup failed (${resp.status})`)
      setActiveSection((await resp.json()) as SectionDetail)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not load cited section.')
    } finally {
      setSectionLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      {/* Top Bar */}
      <header className="h-14 bg-navy-950 text-white border-b border-navy-800 px-5 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-md bg-brass-500/20 border border-brass-500/50 flex items-center justify-center">
            <Scale className="w-4 h-4 text-brass-100" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight leading-none">LexTrace AI</div>
            <div className="text-[11px] text-slate-300 leading-tight">
              Cited Legal Research · Indian IT &amp; Data Protection Law
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3 text-xs">
          <span className="px-2.5 py-1 rounded-full bg-navy-800 border border-navy-700 text-slate-200">
            Day 1 Thin Slice · Offline Extractive Mode
          </span>
          <span className="text-slate-400 hidden sm:inline">Not legal advice</span>
        </div>
      </header>

      {/* 3-Pane Research Workspace */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 min-h-0">
        {/* Left Panel: Verified Corpus & Sample Queries */}
        <aside className="lg:col-span-3 bg-white border-r border-slate-200 p-4 flex flex-col gap-5 overflow-y-auto">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3">
              <BookOpen className="w-3.5 h-3.5" /> Authoritative Corpus ({docs.length})
            </div>
            {docsError && (
              <div className="p-2.5 rounded-md bg-rose-50 border border-rose-200 text-xs text-rose-800">
                {docsError}
              </div>
            )}
            <div className="space-y-2.5">
              {docs.map((doc) => {
                const badge = applicabilityBadge(doc.applicability_status)
                return (
                  <div
                    key={doc.doc_version_id}
                    className="p-3 rounded-lg border border-slate-200 bg-slate-50/70"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="text-xs font-semibold text-navy-900 leading-snug">
                        {doc.title}
                      </div>
                    </div>
                    <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                      <span className={`text-[10px] font-medium px-1.5 py-0.5 rounded border ${badge.cls}`}>
                        {badge.label}
                      </span>
                      <span className="text-[10px] text-slate-500">
                        {doc.unit_count} {doc.doc_type === 'rules' ? 'rules' : 'sections'}
                      </span>
                    </div>
                    <div className="mt-1.5 text-[10px] font-mono text-slate-400 truncate" title={doc.sha256_hash}>
                      SHA-256: {doc.sha256_hash.slice(0, 14)}…
                    </div>
                    {doc.parse_warnings.length > 0 && (
                      <div
                        className="mt-1.5 text-[10px] text-amber-700 flex items-center gap-1"
                        title={doc.parse_warnings.join('\n')}
                      >
                        <AlertTriangle className="w-3 h-3 shrink-0" />
                        {doc.parse_warnings.length} extraction notice(s)
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>

          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
              Test Queries (incl. Refusals)
            </div>
            <div className="space-y-1.5">
              {SAMPLE_QUESTIONS.map((sq) => (
                <button
                  key={sq}
                  type="button"
                  onClick={() => {
                    setQuestion(sq)
                    void runQuery(sq)
                  }}
                  className="w-full text-left text-xs text-slate-700 hover:text-navy-900 hover:bg-slate-100 rounded-md px-2.5 py-2 border border-transparent hover:border-slate-200 transition flex items-start gap-2"
                >
                  <ChevronRight className="w-3.5 h-3.5 text-brass-500 shrink-0 mt-0.5" />
                  <span>{sq}</span>
                </button>
              ))}
            </div>
          </div>
        </aside>

        {/* Main Panel: Research Query & Grounded Answer */}
        <main className="lg:col-span-5 p-5 flex flex-col gap-4 overflow-y-auto">
          <form onSubmit={handleSubmit} className="bg-white rounded-xl border border-slate-200 shadow-sm p-4">
            <label htmlFor="legal-question" className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
              Ask a Statutory Question
            </label>
            <textarea
              id="legal-question"
              rows={3}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="e.g., What are the obligations for reasonable security safeguards under DPDP Rules, 2025?"
              className="w-full resize-none rounded-lg border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-navy-700/30 focus:border-navy-700"
            />
            <div className="mt-3 flex items-center justify-between gap-2">
              <span className="text-[11px] text-slate-500">
                100% local FTS5 + deterministic quote verification · No data leaves this machine
              </span>
              <button
                type="submit"
                disabled={loading || question.trim().length < 3}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-navy-900 text-white text-xs font-medium hover:bg-navy-800 disabled:opacity-50 transition"
              >
                {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Search className="w-3.5 h-3.5" />}
                Research
              </button>
            </div>
          </form>

          {error && (
            <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">
              {error}
            </div>
          )}

          {!result && !loading && (
            <div className="flex-1 flex flex-col items-center justify-center text-center p-10 bg-white rounded-xl border border-dashed border-slate-300">
              <Scale className="w-9 h-9 text-slate-300 mb-3" />
              <p className="text-sm font-medium text-slate-700">Ready for cited statutory research</p>
              <p className="text-xs text-slate-500 mt-1 max-w-sm">
                Ask about sections or rules across the IT Act 2000, DPDP Act 2023, IT Rules 2021, or DPDP Rules 2025.
                Every returned citation is deterministically verified against stored legal text.
              </p>
            </div>
          )}

          {loading && (
            <div className="p-8 bg-white rounded-xl border border-slate-200 flex items-center justify-center gap-2.5 text-sm text-slate-600">
              <Loader2 className="w-4 h-4 animate-spin text-navy-700" />
              Searching corpus &amp; verifying citations…
            </div>
          )}

          {result && !loading && (
            <article className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
              <div
                className={`px-4 py-2.5 border-b flex items-center justify-between text-xs ${
                  result.status === 'refused'
                    ? 'bg-amber-50 border-amber-200 text-amber-900'
                    : 'bg-navy-900 border-navy-800 text-white'
                }`}
              >
                <div className="flex items-center gap-2 font-medium">
                  {result.status === 'refused' ? (
                    <>
                      <ShieldAlert className="w-4 h-4" />
                      Refused ({result.refusal_reason ?? 'insufficient_evidence'})
                    </>
                  ) : (
                    <>
                      <ShieldCheck className="w-4 h-4 text-brass-100" />
                      Extractive Mode · Deterministically Verified
                    </>
                  )}
                </div>
                <div className="flex items-center gap-1.5 opacity-80 font-mono text-[11px]">
                  <Clock className="w-3 h-3" /> {result.latency_ms} ms
                </div>
              </div>

              <div className="p-5 space-y-3">
                <div className="text-xs font-medium text-slate-500">Question: {result.question}</div>
                <div className="text-sm leading-relaxed text-slate-800 whitespace-pre-line font-legal">
                  {result.answer}
                </div>
                <div className="pt-3 border-t border-slate-100 flex flex-wrap gap-2 text-[11px] text-slate-500">
                  <span className="px-2 py-0.5 rounded bg-slate-100 font-mono">
                    {result.retrieval_diagnostics.retrieval_mode}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-slate-100">
                    Explicit hits: {result.retrieval_diagnostics.explicit_found_count}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-slate-100">
                    FTS5 hits: {result.retrieval_diagnostics.fts_count}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-slate-100 font-mono">
                    {result.request_id}
                  </span>
                </div>
              </div>
            </article>
          )}
        </main>

        {/* Right Panel: Citations & Exact Statutory Text Viewer */}
        <aside className="lg:col-span-4 bg-white border-l border-slate-200 p-4 overflow-y-auto flex flex-col gap-4">
          {activeSection ? (
            <div className="flex flex-col gap-3">
              <div className="flex items-center justify-between border-b border-slate-200 pb-2.5">
                <div className="text-xs font-semibold uppercase tracking-wider text-navy-900 flex items-center gap-1.5">
                  <FileText className="w-3.5 h-3.5 text-brass-500" />
                  Exact Statutory Source
                </div>
                <button
                  type="button"
                  onClick={() => setActiveSection(null)}
                  className="p-1 rounded hover:bg-slate-100 text-slate-500"
                  aria-label="Close section viewer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
              <div>
                <div className="text-xs text-slate-500">{activeSection.doc_title}</div>
                <h2 className="text-base font-semibold text-navy-900 mt-0.5">
                  {activeSection.canonical_ref}
                  {activeSection.title ? ` — ${activeSection.title}` : ''}
                </h2>
                <div className="mt-2 flex flex-wrap items-center gap-1.5">
                  <span
                    className={`text-[10px] font-medium px-2 py-0.5 rounded border ${applicabilityBadge(activeSection.applicability_status).cls}`}
                  >
                    {applicabilityBadge(activeSection.applicability_status).label}
                  </span>
                  {activeSection.effective_date && (
                    <span className="text-[10px] text-slate-600 bg-slate-100 px-2 py-0.5 rounded">
                      Effective: {activeSection.effective_date}
                    </span>
                  )}
                  {activeSection.page_start && (
                    <span className="text-[10px] text-slate-600 bg-slate-100 px-2 py-0.5 rounded">
                      PDF p.{activeSection.page_start}
                      {activeSection.page_end && activeSection.page_end !== activeSection.page_start
                        ? `–${activeSection.page_end}`
                        : ''}
                    </span>
                  )}
                </div>
                {activeSection.source_url && (
                  <a
                    href={activeSection.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-2 inline-flex items-center gap-1 text-[11px] text-navy-700 hover:underline"
                  >
                    Official source <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
              <pre className="whitespace-pre-wrap text-xs leading-relaxed font-legal bg-slate-50 border border-slate-200 rounded-lg p-3.5 text-slate-800 max-h-[55vh] overflow-y-auto">
                {activeSection.text}
              </pre>
              {activeSection.cross_references.length > 0 && (
                <div>
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                    Cross-References
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {activeSection.cross_references.map((xr, i) =>
                      xr.target_section_id ? (
                        <button
                          key={`${xr.target_ref}-${i}`}
                          type="button"
                          onClick={() => void openSection(xr.target_section_id!)}
                          className="text-[11px] px-2 py-0.5 rounded bg-navy-900/5 hover:bg-navy-900/10 text-navy-900 border border-navy-900/15"
                        >
                          {xr.target_canonical || xr.target_ref}
                        </button>
                      ) : (
                        <span
                          key={`${xr.target_ref}-${i}`}
                          className="text-[11px] px-2 py-0.5 rounded bg-slate-100 text-slate-500 border border-slate-200"
                        >
                          {xr.target_ref}
                        </span>
                      ),
                    )}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <>
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                <CheckCircle2 className="w-3.5 h-3.5" />
                Verified Evidence &amp; Citations ({result?.citations.length ?? 0})
              </div>
              {sectionLoading && (
                <div className="text-xs text-slate-500 flex items-center gap-2">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" /> Loading exact section…
                </div>
              )}
              {!result && (
                <p className="text-xs text-slate-400">
                  Citations returned for your question will appear here. Click any citation to inspect the exact stored statutory text and cross-references.
                </p>
              )}
              {result && result.citations.length === 0 && (
                <p className="text-xs text-slate-500 italic">No citations returned for this query.</p>
              )}
              <div className="space-y-3">
                {result?.citations.map((c, idx) => {
                  const badge = applicabilityBadge(c.applicability_status)
                  const isVerified = c.verification_status.startsWith('verified')
                  return (
                    <button
                      key={`${c.section_id}-${idx}`}
                      type="button"
                      onClick={() => void openSection(c.section_id)}
                      className={`w-full text-left p-3 rounded-lg border transition hover:shadow-sm ${
                        c.is_endorsed
                          ? 'border-slate-200 bg-slate-50/70 hover:border-navy-700'
                          : 'border-amber-200 bg-amber-50/50 hover:border-amber-400'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-navy-900">
                          {c.short_code} · {c.canonical_ref}
                        </span>
                        <span
                          className={`text-[10px] font-medium px-1.5 py-0.5 rounded border ${
                            c.is_endorsed && isVerified
                              ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                              : c.verification_status === 'closest_unendorsed'
                                ? 'bg-amber-50 text-amber-800 border-amber-200'
                                : 'bg-rose-50 text-rose-800 border-rose-200'
                          }`}
                        >
                          {c.verification_status === 'verified_exact'
                            ? 'Exact Match'
                            : c.verification_status === 'verified_normalized'
                              ? 'Verified'
                              : c.verification_status === 'closest_unendorsed'
                                ? 'Closest (Unendorsed)'
                                : 'Failed'}
                        </span>
                      </div>
                      {c.title && <div className="text-[11px] text-slate-600 mt-0.5">{c.title}</div>}
                      <blockquote className="mt-2 text-[11px] font-legal text-slate-700 border-l-2 border-brass-500 pl-2.5 line-clamp-4">
                        &ldquo;{c.quoted_text}&rdquo;
                      </blockquote>
                      <div className="mt-2 flex flex-wrap items-center gap-1.5">
                        <span className={`text-[10px] px-1.5 py-0.5 rounded border ${badge.cls}`}>
                          {badge.label}
                        </span>
                        {c.page_start && (
                          <span className="text-[10px] text-slate-500">p.{c.page_start}</span>
                        )}
                        <span className="text-[10px] text-navy-700 ml-auto font-medium">
                          Inspect full text →
                        </span>
                      </div>
                    </button>
                  )
                })}
              </div>
            </>
          )}
        </aside>
      </div>
    </div>
  )
}
