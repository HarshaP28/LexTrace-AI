import { useEffect, useState, FormEvent } from 'react'
import { Search, Loader2, ChevronRight } from 'lucide-react'
import { apiFetch, badgeForStatus } from '../api'
import type { CorpusDocument, SectionDetail, SectionSummary } from '../types'
import { SectionViewer } from './SectionViewer'

interface Props {
  documents: CorpusDocument[]
  initialDocVersionId: string | null
  activeMatterId: string | null
}

interface SearchHit {
  section_id: string
  short_code: string
  canonical_ref: string
  title: string
  applicability_status: string
  match_source: string
  score: number
}

export function SectionBrowserView({ documents, initialDocVersionId, activeMatterId }: Props) {
  const [selectedVer, setSelectedVer] = useState<string>(initialDocVersionId || documents[0]?.doc_version_id || '')
  const [sections, setSections] = useState<SectionSummary[]>([])
  const [loadingTree, setLoadingTree] = useState(false)
  const [query, setQuery] = useState('')
  const [searchResults, setSearchResults] = useState<SearchHit[] | null>(null)
  const [searchMode, setSearchMode] = useState('')
  const [searching, setSearching] = useState(false)
  const [activeSection, setActiveSection] = useState<SectionDetail | null>(null)
  const [loadingSec, setLoadingSec] = useState(false)

  useEffect(() => {
    if (initialDocVersionId) setSelectedVer(initialDocVersionId)
  }, [initialDocVersionId])

  useEffect(() => {
    if (!selectedVer && documents[0]) {
      setSelectedVer(documents[0].doc_version_id)
      return
    }
    if (!selectedVer) return
    setLoadingTree(true)
    apiFetch<{ sections: SectionSummary[] }>(`/api/documents/${selectedVer}/sections`)
      .then((d) => setSections(d.sections))
      .catch(() => setSections([]))
      .finally(() => setLoadingTree(false))
  }, [selectedVer, documents])

  async function openSection(id: string) {
    setLoadingSec(true)
    try {
      const s = await apiFetch<SectionDetail>(`/api/sections/${id}`)
      setActiveSection(s)
    } finally {
      setLoadingSec(false)
    }
  }

  async function handleSearch(e: FormEvent) {
    e.preventDefault()
    if (query.trim().length < 2) return
    setSearching(true)
    try {
      const res = await apiFetch<{ results: SearchHit[]; diagnostics: { retrieval_mode: string } }>(
        `/api/sections/search?q=${encodeURIComponent(query.trim())}&top_k=15`,
      )
      setSearchResults(res.results)
      setSearchMode(res.diagnostics.retrieval_mode)
    } finally {
      setSearching(false)
    }
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 h-[calc(100vh-3.5rem)]">
      {/* Left: Act Selector & Section Tree */}
      <div className="lg:col-span-5 border-r border-slate-200 bg-white flex flex-col min-h-0">
        <div className="p-4 border-b border-slate-200 space-y-3">
          <select
            value={selectedVer}
            onChange={(e) => { setSelectedVer(e.target.value); setSearchResults(null) }}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium bg-white"
          >
            {documents.map((d) => (
              <option key={d.doc_version_id} value={d.doc_version_id}>
                {d.title} ({d.unit_count})
              </option>
            ))}
          </select>

          <form onSubmit={handleSearch} className="flex gap-2">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Hybrid search (keyword + BGE semantic)…"
              className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs focus:outline-none focus:border-navy-700"
            />
            <button
              type="submit"
              disabled={searching}
              className="px-3 py-1.5 rounded-lg bg-navy-900 text-white text-xs font-medium flex items-center gap-1.5"
            >
              {searching ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Search className="w-3.5 h-3.5" />}
              Find
            </button>
          </form>
        </div>

        <div className="flex-1 overflow-y-auto p-3 space-y-1">
          {searchResults ? (
            <>
              <div className="flex items-center justify-between px-2 py-1 text-[11px] text-slate-500">
                <span>{searchResults.length} hybrid hit(s) · <code className="bg-slate-100 px-1 rounded">{searchMode}</code></span>
                <button type="button" onClick={() => setSearchResults(null)} className="text-navy-700 hover:underline">
                  Clear search
                </button>
              </div>
              {searchResults.map((hit) => (
                <button
                  key={hit.section_id}
                  type="button"
                  onClick={() => void openSection(hit.section_id)}
                  className="w-full text-left px-3 py-2 rounded-lg hover:bg-slate-100 border border-transparent hover:border-slate-200 flex items-center justify-between gap-2"
                >
                  <div className="min-w-0">
                    <div className="text-xs font-semibold text-navy-900">
                      {hit.short_code} · {hit.canonical_ref}
                    </div>
                    <div className="text-[11px] text-slate-500 truncate">{hit.title}</div>
                  </div>
                  <span className="shrink-0 text-[10px] px-1.5 py-0.5 rounded bg-slate-100 font-mono text-slate-600">
                    {hit.match_source}
                  </span>
                </button>
              ))}
            </>
          ) : loadingTree ? (
            <div className="p-4 text-xs text-slate-500 flex items-center gap-2">
              <Loader2 className="w-3.5 h-3.5 animate-spin" /> Loading statutory tree…
            </div>
          ) : (
            sections.map((s) => {
              const isContainer = s.node_type === 'chapter' || s.node_type === 'part' || s.node_type === 'schedule'
              const badge = badgeForStatus(s.applicability_status)
              return (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => void openSection(s.id)}
                  className={`w-full text-left px-2.5 py-1.5 rounded-md hover:bg-slate-100 flex items-center gap-2 ${
                    isContainer ? 'bg-slate-50 font-semibold text-navy-900 mt-1.5 text-xs' : 'pl-6 text-xs text-slate-700'
                  } ${activeSection?.id === s.id ? 'bg-navy-900/10 border border-navy-900/20' : ''}`}
                >
                  <ChevronRight className={`w-3 h-3 shrink-0 ${isContainer ? 'text-brass-500' : 'text-slate-300'}`} />
                  <span className="truncate flex-1">
                    <strong>{s.canonical_ref}</strong>
                    {s.title ? ` — ${s.title}` : ''}
                  </span>
                  {!isContainer && s.applicability_status !== 'ENACTED_COMMENCED' && (
                    <span className={`shrink-0 text-[9px] px-1 py-0.5 rounded border ${badge.cls}`}>
                      {s.applicability_status === 'ENACTED_PENDING_COMMENCEMENT' ? 'Pending' : 'Partial'}
                    </span>
                  )}
                </button>
              )
            })
          )}
        </div>
      </div>

      {/* Right: Full Section Text Viewer */}
      <div className="lg:col-span-7 p-6 overflow-y-auto bg-slate-50">
        {activeSection || loadingSec ? (
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <SectionViewer
              section={activeSection}
              loading={loadingSec}
              activeMatterId={activeMatterId}
              onClose={() => setActiveSection(null)}
              onOpenSection={(id) => void openSection(id)}
            />
          </div>
        ) : (
          <div className="h-full flex items-center justify-center text-sm text-slate-400">
            Select any chapter, section, or rule on the left to inspect its exact text and cross-references.
          </div>
        )}
      </div>
    </div>
  )
}
