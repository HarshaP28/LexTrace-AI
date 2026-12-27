import { useState } from 'react'
import {
  CheckCircle2,
  Clock,
  Copy,
  Check,
  ExternalLink,
  ShieldAlert,
  ShieldCheck,
  Scale,
  ArrowRight,
  AlertTriangle,
} from 'lucide-react'
import { badgeForStatus } from '../api'
import type { Citation, ThreadMessage } from '../types'

interface Props {
  queryText: string
  message: ThreadMessage
  isSelected: boolean
  onSelect: () => void
  onOpenSection: (sectionId: string) => void
}

function refusalLabel(reason: string | null): string {
  switch (reason) {
    case 'nonexistent_section_or_rule':
      return 'Provision Not Found'
    case 'out_of_scope':
      return 'Outside Statutory Scope'
    case 'prompt_injection_detected':
      return 'Security Policy Block'
    case 'citation_verification_failed':
      return 'Verification Failed — Declined'
    case 'insufficient_evidence':
      return 'Insufficient Evidence'
    default:
      return 'Cannot Verify Reliably'
  }
}

/**
 * Renders a legal research answer as a formal law-firm memorandum (never a casual chat bubble).
 * Zero raw Markdown syntax (** / >) is ever leaked to the user.
 */
export function LegalBriefCard({ queryText, message, isSelected, onSelect, onOpenSection }: Props) {
  const [copiedId, setCopiedId] = useState<string | null>(null)
  const isRefused = message.status === 'refused'
  const endorsed = message.citations.filter((c) => c.is_endorsed)
  const unendorsed = message.citations.filter((c) => !c.is_endorsed)

  function copyCitation(c: Citation) {
    const formatted = `${c.doc_title}, ${c.canonical_ref}${c.title ? ` (${c.title})` : ''} — "${c.quoted_text}"`
    void navigator.clipboard?.writeText(formatted).then(() => {
      setCopiedId(c.section_id)
      setTimeout(() => setCopiedId(null), 1800)
    })
  }

  return (
    <article
      onClick={onSelect}
      className={`bg-paper rounded-xl border transition overflow-hidden shadow-sm cursor-pointer ${
        isRefused
          ? 'border-amber-300 border-l-4 border-l-amber-500'
          : isSelected
            ? 'border-navy-700 border-l-4 border-l-navy-900 shadow-md'
            : 'border-slate-200 border-l-4 border-l-navy-900 hover:border-navy-700/60'
      }`}
    >
      {/* Formal Memorandum Header */}
      <div
        className={`px-5 py-3 border-b flex flex-wrap items-center justify-between gap-2 ${
          isRefused ? 'bg-amber-50/90 border-amber-200' : 'bg-white border-slate-200'
        }`}
      >
        <div className="flex items-center gap-2">
          {isRefused ? (
            <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-amber-900">
              <ShieldAlert className="w-4 h-4 text-amber-600" />
              Declined · {refusalLabel(message.refusal_reason)}
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-navy-900">
              <ShieldCheck className="w-4 h-4 text-emerald-700" />
              {message.mode_used === 'extractive'
                ? 'Verified Statutory Extract'
                : `Grounded Legal Brief (${message.mode_used})`}
            </span>
          )}
          {!isRefused && (
            <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
              {endorsed.length} Verified {endorsed.length === 1 ? 'Authority' : 'Authorities'}
            </span>
          )}
        </div>

        <div className="flex items-center gap-3 text-[11px] text-slate-500 font-mono">
          {message.request_id && <span className="hidden sm:inline">{message.request_id}</span>}
          <span className="inline-flex items-center gap-1">
            <Clock className="w-3 h-3" /> {message.latency_ms ?? 0} ms
          </span>
        </div>
      </div>

      {/* Research Question Eyebrow */}
      <div className="px-5 pt-4 pb-3 border-b border-dashed border-slate-200 bg-slate-50/50">
        <div className="text-[10px] font-semibold uppercase tracking-widest text-brass-600 mb-1 flex items-center gap-1.5">
          <Scale className="w-3 h-3" /> Research Inquiry
        </div>
        <h3 className="text-sm font-semibold text-navy-950 leading-snug">{queryText}</h3>
      </div>

      {/* Body */}
      <div className="p-5 space-y-4">
        {isRefused ? (
          <div className="space-y-3">
            <div className="p-4 rounded-lg bg-amber-50/80 border border-amber-200 text-[13px] leading-relaxed font-legal text-amber-950">
              {message.content}
            </div>
            {unendorsed.length > 0 && (
              <div className="text-[11px] text-slate-600 flex items-center gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0" />
                <span>
                  {unendorsed.length} nearby provision{unendorsed.length === 1 ? '' : 's'} shown in the Evidence panel on the right for reference only — not endorsed as answering your question.
                </span>
              </div>
            )}
          </div>
        ) : (
          <>
            {/* Grounded LLM prose (only if not extractive — extractive renders clean authority cards below!) */}
            {message.mode_used !== 'extractive' ? (
              <div className="text-[13.5px] leading-relaxed font-legal text-slate-800 whitespace-pre-line">
                {message.content}
              </div>
            ) : (
              <p className="text-xs text-slate-600 leading-relaxed">
                Retrieved offline using <strong>Explicit Reference Parsing + FTS5 BM25 + Local ONNX BGE-small Embeddings (RRF)</strong>. Every quotation below is verified deterministically against the stored statutory text — zero generative rewriting.
              </p>
            )}

            {/* Structured Statutory Authorities List */}
            {endorsed.length > 0 && (
              <div className="space-y-3">
                <div className="text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                  Applicable Statutory Provisions
                </div>
                {endorsed.map((c, idx) => {
                  const statusBadge = badgeForStatus(c.applicability_status)
                  const isExact = c.verification_status === 'verified_exact'
                  return (
                    <div
                      key={`${c.section_id}-${idx}`}
                      className="rounded-lg border border-slate-200 bg-white p-3.5 hover:border-navy-700/50 transition"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-navy-900 text-white text-[10px] font-bold shrink-0">
                              {idx + 1}
                            </span>
                            <span className="text-xs font-bold text-navy-950">
                              {c.doc_title}, {c.canonical_ref}
                            </span>
                          </div>
                          {c.title && (
                            <div className="text-[11.5px] text-slate-600 mt-1 ml-7 font-medium">
                              {c.title}
                            </div>
                          )}
                        </div>
                        <div className="flex flex-wrap items-center gap-1.5 ml-7 sm:ml-0">
                          <span className={`text-[10px] font-semibold px-2 py-0.5 rounded border ${statusBadge.cls}`}>
                            {statusBadge.label}
                          </span>
                          <span className="text-[10px] font-medium px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200 inline-flex items-center gap-1">
                            <CheckCircle2 className="w-3 h-3" />
                            {isExact ? 'Exact Match' : 'Verified'}
                          </span>
                        </div>
                      </div>

                      <blockquote className="mt-2.5 ml-7 pl-3 border-l-2 border-brass-500 text-[12.5px] leading-relaxed font-legal text-slate-800 bg-slate-50/70 py-2 pr-3 rounded-r">
                        &ldquo;{c.quoted_text}&rdquo;
                      </blockquote>

                      <div className="mt-2.5 ml-7 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                        <div className="flex items-center gap-3 text-slate-500">
                          {c.page_start && <span>Gazette / PDF p.{c.page_start}</span>}
                          {c.effective_date && <span>Effective: {c.effective_date}</span>}
                          {c.source_url && (
                            <a
                              href={c.source_url}
                              target="_blank"
                              rel="noreferrer"
                              onClick={(e) => e.stopPropagation()}
                              className="inline-flex items-center gap-1 text-navy-700 hover:underline"
                            >
                              Official Source <ExternalLink className="w-3 h-3" />
                            </a>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation()
                              copyCitation(c)
                            }}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 bg-white hover:bg-slate-50 text-slate-600 font-medium"
                          >
                            {copiedId === c.section_id ? (
                              <>
                                <Check className="w-3 h-3 text-emerald-600" /> Copied
                              </>
                            ) : (
                              <>
                                <Copy className="w-3 h-3" /> Copy Cite
                              </>
                            )}
                          </button>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation()
                              onOpenSection(c.section_id)
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-navy-900 hover:bg-navy-800 text-white font-medium"
                          >
                            Inspect Full Text <ArrowRight className="w-3 h-3" />
                          </button>
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </>
        )}
      </div>
    </article>
  )
}
