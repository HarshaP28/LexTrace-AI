import { useEffect, useState } from 'react'
import { Pin, Trash2, Save, ExternalLink } from 'lucide-react'
import { apiFetch, badgeForStatus } from '../api'
import type { Matter, PinItem } from '../types'

interface Props {
  matters: Matter[]
}

export function PinnedView({ matters }: Props) {
  const [pins, setPins] = useState<PinItem[]>([])
  const [filterMatter, setFilterMatter] = useState('')
  const [notesDraft, setNotesDraft] = useState<Record<string, string>>({})

  async function loadPins(mid: string) {
    const url = mid ? `/api/pins?matter_id=${encodeURIComponent(mid)}` : '/api/pins'
    const res = await apiFetch<{ pins: PinItem[] }>(url)
    setPins(res.pins)
    const drafts: Record<string, string> = {}
    res.pins.forEach((p) => { drafts[p.id] = p.note })
    setNotesDraft(drafts)
  }

  useEffect(() => {
    void loadPins(filterMatter)
  }, [filterMatter])

  async function saveNote(pinId: string) {
    await apiFetch(`/api/pins/${pinId}`, {
      method: 'PATCH',
      body: JSON.stringify({ note: notesDraft[pinId] ?? '' }),
    })
    await loadPins(filterMatter)
  }

  async function removePin(pinId: string) {
    await apiFetch(`/api/pins/${pinId}`, { method: 'DELETE' })
    await loadPins(filterMatter)
  }

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
        <div>
          <h2 className="text-lg font-semibold text-navy-900 flex items-center gap-2">
            <Pin className="w-5 h-5 text-brass-500" />
            Pinned Evidence &amp; Associate Notes
          </h2>
          <p className="text-xs text-slate-500">Saved statutory provisions included in printable matter exports.</p>
        </div>
        <select
          value={filterMatter}
          onChange={(e) => setFilterMatter(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white"
        >
          <option value="">All matters</option>
          {matters.map((m) => (
            <option key={m.id} value={m.id}>{m.title}</option>
          ))}
        </select>
      </div>

      {pins.length === 0 ? (
        <div className="p-10 bg-white rounded-xl border border-dashed border-slate-300 text-center text-sm text-slate-500">
          No pinned sections yet. Open any citation in the Workspace or Section Browser and click <strong>Pin Evidence</strong>.
        </div>
      ) : (
        <div className="space-y-4">
          {pins.map((p) => {
            const badge = badgeForStatus(p.applicability_status)
            return (
              <div key={p.id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2.5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="text-xs text-slate-500">
                      {p.doc_title} {p.matter_title ? `· Matter: ${p.matter_title}` : ''}
                    </div>
                    <h3 className="text-sm font-semibold text-navy-900">
                      {p.canonical_ref}{p.title ? ` — ${p.title}` : ''}
                    </h3>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className={`text-[10px] px-2 py-0.5 rounded border ${badge.cls}`}>{badge.label}</span>
                    {p.source_url && (
                      <a href={p.source_url} target="_blank" rel="noreferrer" className="text-slate-500 hover:text-navy-900">
                        <ExternalLink className="w-3.5 h-3.5" />
                      </a>
                    )}
                    <button type="button" onClick={() => void removePin(p.id)} className="text-rose-600 hover:text-rose-800" aria-label="Unpin">
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
                <pre className="whitespace-pre-wrap text-xs font-legal bg-slate-50 border border-slate-200 rounded p-3 max-h-40 overflow-y-auto text-slate-800">
                  {p.text}
                </pre>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={notesDraft[p.id] ?? ''}
                    onChange={(e) => setNotesDraft((prev) => ({ ...prev, [p.id]: e.target.value }))}
                    placeholder="Add associate note…"
                    className="flex-1 rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => void saveNote(p.id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-navy-900 text-white text-xs font-medium"
                  >
                    <Save className="w-3 h-3" /> Save
                  </button>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
