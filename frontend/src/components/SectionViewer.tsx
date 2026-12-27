import { useState } from 'react'
import { X, ExternalLink, Pin, FileText, Loader2 } from 'lucide-react'
import { apiFetch, badgeForStatus } from '../api'
import type { SectionDetail } from '../types'

interface Props {
  section: SectionDetail | null
  loading: boolean
  activeMatterId?: string | null
  onClose: () => void
  onOpenSection: (sectionId: string) => void
  onPinned?: () => void
}

export function SectionViewer({ section, loading, activeMatterId, onClose, onOpenSection, onPinned }: Props) {
  const [note, setNote] = useState('')
  const [pinMsg, setPinMsg] = useState<string | null>(null)

  async function handlePin() {
    if (!section) return
    try {
      await apiFetch('/api/pins', {
        method: 'POST',
        body: JSON.stringify({
          section_id: section.id,
          matter_id: activeMatterId || null,
          note,
        }),
      })
      setPinMsg('Pinned to evidence.')
      setNote('')
      onPinned?.()
      setTimeout(() => setPinMsg(null), 2500)
    } catch (e) {
      setPinMsg(e instanceof Error ? e.message : 'Failed to pin section.')
    }
  }

  if (loading) {
    return (
      <div className="p-6 text-xs text-slate-500 flex items-center gap-2">
        <Loader2 className="w-4 h-4 animate-spin" /> Loading exact statutory text…
      </div>
    )
  }
  if (!section) return null

  const badge = badgeForStatus(section.applicability_status)

  return (
    <div className="flex flex-col gap-3 h-full">
      <div className="flex items-center justify-between border-b border-slate-200 pb-2.5">
        <div className="text-xs font-semibold uppercase tracking-wider text-navy-900 flex items-center gap-1.5">
          <FileText className="w-3.5 h-3.5 text-brass-500" />
          Exact Statutory Provision
        </div>
        <button
          type="button"
          onClick={onClose}
          className="p-1 rounded hover:bg-slate-100 text-slate-500"
          aria-label="Close section viewer"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <div>
        <div className="text-xs text-slate-500">{section.doc_title}</div>
        <h3 className="text-base font-semibold text-navy-900 mt-0.5">
          {section.canonical_ref}
          {section.title ? ` — ${section.title}` : ''}
        </h3>
        <div className="mt-2 flex flex-wrap gap-1.5">
          <span className={`text-[10px] font-medium px-2 py-0.5 rounded border ${badge.cls}`}>
            {badge.label}
          </span>
          {section.effective_date && (
            <span className="text-[10px] text-slate-600 bg-slate-100 px-2 py-0.5 rounded">
              Effective: {section.effective_date}
            </span>
          )}
          {section.page_start && (
            <span className="text-[10px] text-slate-600 bg-slate-100 px-2 py-0.5 rounded">
              p.{section.page_start}
              {section.page_end && section.page_end !== section.page_start ? `–${section.page_end}` : ''}
            </span>
          )}
        </div>
        {section.source_url && (
          <a
            href={section.source_url}
            target="_blank"
            rel="noreferrer"
            className="mt-2 inline-flex items-center gap-1 text-[11px] text-navy-700 hover:underline"
          >
            Official Source <ExternalLink className="w-3 h-3" />
          </a>
        )}
      </div>

      <pre className="whitespace-pre-wrap text-xs leading-relaxed font-legal bg-slate-50 border border-slate-200 rounded-lg p-3.5 text-slate-800 overflow-y-auto max-h-[48vh]">
        {section.text}
      </pre>

      {/* Pin Evidence Control */}
      <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 space-y-2">
        <input
          type="text"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder="Optional research note for pinned section…"
          className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs bg-white focus:outline-none focus:border-navy-700"
        />
        <div className="flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={() => void handlePin()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-navy-900 text-white text-xs font-medium hover:bg-navy-800"
          >
            <Pin className="w-3 h-3" /> Pin Evidence
          </button>
          {pinMsg && <span className="text-[11px] text-emerald-700 font-medium">{pinMsg}</span>}
        </div>
      </div>

      {section.cross_references.length > 0 && (
        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
            Cross-References
          </div>
          <div className="flex flex-wrap gap-1.5">
            {section.cross_references.map((xr, idx) =>
              xr.target_section_id ? (
                <button
                  key={`${xr.target_ref}-${idx}`}
                  type="button"
                  onClick={() => onOpenSection(xr.target_section_id!)}
                  className="text-[11px] px-2 py-0.5 rounded bg-navy-900/5 hover:bg-navy-900/10 text-navy-900 border border-navy-900/15"
                >
                  {xr.target_canonical || xr.target_ref}
                </button>
              ) : (
                <span
                  key={`${xr.target_ref}-${idx}`}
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
  )
}
