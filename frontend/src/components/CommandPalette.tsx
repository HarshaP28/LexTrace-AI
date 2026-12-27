import { useEffect, useState } from 'react'
import {
  Activity,
  BarChart3,
  BookOpen,
  FileSearch,
  Pin,
  Scale,
  Search,
  Server,
  ArrowRight,
  Loader2,
  X,
} from 'lucide-react'
import { apiFetch } from '../api'

type NavTab = 'workspace' | 'library' | 'sections' | 'pinned' | 'eval' | 'settings' | 'logs'

interface Props {
  open: boolean
  onClose: () => void
  onNavigate: (tab: NavTab) => void
  onRunQuery: (q: string) => void
  onOpenSection: (sectionId: string) => void
}

interface QuickHit {
  section_id: string
  short_code: string
  canonical_ref: string
  title: string
  match_source: string
}

const NAV_ACTIONS: Array<{ id: NavTab; label: string; desc: string; icon: typeof Scale }> = [
  { id: 'workspace', label: 'Research Desk', desc: 'Cited queries, matters & legal briefs', icon: Scale },
  { id: 'library', label: 'Document Library', desc: '4 verified statutes, SHA-256 & uploads', icon: BookOpen },
  { id: 'sections', label: 'Statute Index', desc: 'Tree browser & hybrid semantic search', icon: FileSearch },
  { id: 'pinned', label: 'Pinned Evidence', desc: 'Saved provisions & associate notes', icon: Pin },
  { id: 'eval', label: 'Evaluation Suite', desc: 'Live 40-Q benchmark & accuracy charts', icon: BarChart3 },
  { id: 'settings', label: 'System & Privacy', desc: 'ONNX embeddings & LLM disclosure', icon: Server },
  { id: 'logs', label: 'Audit & Tool Logs', desc: 'Request latency & bounded tool traces', icon: Activity },
]

export function CommandPalette({ open, onClose, onNavigate, onRunQuery, onOpenSection }: Props) {
  const [term, setTerm] = useState('')
  const [hits, setHits] = useState<QuickHit[]>([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!open) {
      setTerm('')
      setHits([])
      return
    }
    const q = term.trim()
    if (q.length < 3) {
      setHits([])
      return
    }
    const timer = setTimeout(() => {
      setLoading(true)
      apiFetch<{ results: QuickHit[] }>(`/api/sections/search?q=${encodeURIComponent(q)}&top_k=5`)
        .then((res) => setHits(res.results))
        .catch(() => setHits([]))
        .finally(() => setLoading(false))
    }, 220)
    return () => clearTimeout(timer)
  }, [term, open])

  if (!open) return null

  return (
    <div
      className="fixed inset-0 z-50 bg-navy-950/65 backdrop-blur-xs flex items-start justify-center pt-[12vh] px-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-xl bg-white rounded-2xl border border-slate-200 shadow-2xl overflow-hidden animate-fade-up"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 px-4 py-3.5 border-b border-slate-200 bg-slate-50/70">
          {loading ? (
            <Loader2 className="w-4 h-4 animate-spin text-navy-700 shrink-0" />
          ) : (
            <Search className="w-4 h-4 text-brass-600 shrink-0" />
          )}
          <input
            autoFocus
            type="text"
            value={term}
            onChange={(e) => setTerm(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Escape') onClose()
              if (e.key === 'Enter' && term.trim().length >= 3) {
                onRunQuery(term.trim())
                onClose()
              }
            }}
            placeholder="Search any Indian IT/DPDP section, or press Enter to research…"
            className="flex-1 bg-transparent text-sm text-navy-950 placeholder:text-slate-400 focus:outline-none"
          />
          <button type="button" onClick={onClose} className="p-1 rounded hover:bg-slate-200 text-slate-500">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="max-h-[60vh] overflow-y-auto p-2 space-y-2">
          {term.trim().length >= 3 && (
            <button
              type="button"
              onClick={() => {
                onRunQuery(term.trim())
                onClose()
              }}
              className="w-full text-left px-3 py-2.5 rounded-xl bg-navy-900 text-white hover:bg-navy-800 flex items-center justify-between gap-2 text-xs font-medium"
            >
              <span>Run verified statutory inquiry: &ldquo;{term.trim()}&rdquo;</span>
              <ArrowRight className="w-3.5 h-3.5 text-brass-200 shrink-0" />
            </button>
          )}

          {hits.length > 0 && (
            <div className="pt-1">
              <div className="px-3 py-1 text-[10px] font-semibold uppercase tracking-widest text-slate-400">
                Hybrid Statute Matches (BM25 + ONNX BGE)
              </div>
              {hits.map((h) => (
                <button
                  key={h.section_id}
                  type="button"
                  onClick={() => {
                    onNavigate('workspace')
                    onOpenSection(h.section_id)
                    onClose()
                  }}
                  className="w-full text-left px-3 py-2 rounded-lg hover:bg-slate-100 flex items-center justify-between gap-2"
                >
                  <div className="min-w-0">
                    <div className="text-xs font-semibold text-navy-950">
                      {h.short_code} · {h.canonical_ref}
                    </div>
                    <div className="text-[11px] text-slate-500 truncate">{h.title}</div>
                  </div>
                  <span className="text-[9.5px] font-mono px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 shrink-0">
                    {h.match_source}
                  </span>
                </button>
              ))}
            </div>
          )}

          <div>
            <div className="px-3 py-1 text-[10px] font-semibold uppercase tracking-widest text-slate-400">
              Jump to Module
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-1">
              {NAV_ACTIONS.map(({ id, label, desc, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => {
                    onNavigate(id)
                    onClose()
                  }}
                  className="text-left px-3 py-2 rounded-lg hover:bg-slate-100 flex items-start gap-2.5 transition"
                >
                  <Icon className="w-4 h-4 text-brass-600 mt-0.5 shrink-0" />
                  <div>
                    <div className="text-xs font-semibold text-navy-950">{label}</div>
                    <div className="text-[10.5px] text-slate-500">{desc}</div>
                  </div>
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="px-4 py-2 border-t border-slate-100 bg-slate-50 flex items-center justify-between text-[10px] text-slate-500">
          <span>
            <kbd className="px-1.5 py-0.5 bg-white border border-slate-300 rounded font-mono">Enter</kbd> to research ·{' '}
            <kbd className="px-1.5 py-0.5 bg-white border border-slate-300 rounded font-mono">Esc</kbd> to close
          </span>
          <span>100% local hybrid search</span>
        </div>
      </div>
    </div>
  )
}
