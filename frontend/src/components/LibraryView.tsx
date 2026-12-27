import { useState, FormEvent } from 'react'
import { Upload, BookOpen, ExternalLink, AlertTriangle, CheckCircle2, Loader2 } from 'lucide-react'
import { apiFetch, badgeForStatus } from '../api'
import type { CorpusDocument } from '../types'
import { CommencementTimeline } from './CommencementTimeline'

interface Props {
  documents: CorpusDocument[]
  onUploaded: () => void
  onBrowseDoc: (docVersionId: string) => void
}

export function LibraryView({ documents, onUploaded, onBrowseDoc }: Props) {
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [shortCode, setShortCode] = useState('')
  const [docType, setDocType] = useState('rules')
  const [versionLabel, setVersionLabel] = useState('v1.0')
  const [issuer, setIssuer] = useState('MeitY')
  const [applicability, setApplicability] = useState('UNVERIFIED_UPLOAD')
  const [sourceUrl, setSourceUrl] = useState('')
  const [uploading, setUploading] = useState(false)
  const [uploadMsg, setUploadMsg] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null)

  async function handleUpload(e: FormEvent) {
    e.preventDefault()
    if (!file) return
    setUploading(true)
    setUploadMsg(null)
    try {
      const fd = new FormData()
      fd.append('file', file)
      fd.append('title', title)
      fd.append('short_code', shortCode)
      fd.append('doc_type', docType)
      fd.append('version_label', versionLabel)
      fd.append('issuer', issuer)
      fd.append('applicability_status', applicability)
      if (sourceUrl.trim()) fd.append('source_url', sourceUrl.trim())
      const res = await apiFetch<{
        short_code: string
        section_count: number
        parse_status: string
        sha256_hash: string
        warnings: string[]
      }>('/api/documents/upload', { method: 'POST', body: fd })
      setUploadMsg({
        kind: 'ok',
        text: `Uploaded ${res.short_code}: status=${res.parse_status}, sections=${res.section_count}, SHA-256=${res.sha256_hash.slice(0, 12)}…`,
      })
      setFile(null)
      setTitle('')
      setShortCode('')
      setSourceUrl('')
      onUploaded()
    } catch (err) {
      setUploadMsg({ kind: 'err', text: err instanceof Error ? err.message : 'Upload failed.' })
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      <div className="flex items-end justify-between border-b border-slate-200 pb-3">
        <div>
          <h2 className="text-lg font-semibold text-navy-900">Authoritative Legal Document Library</h2>
          <p className="text-xs text-slate-500">
            SHA-256 verified originals preserved locally. Deduplicated and versioned on ingestion.
          </p>
        </div>
        <span className="text-xs font-medium text-slate-600">{documents.length} active document(s)</span>
      </div>

      <div className="hero-navy-mesh rounded-2xl overflow-hidden card-elevated grid grid-cols-1 md:grid-cols-12 items-center text-white">
        <div className="md:col-span-7 p-6 space-y-2">
          <div className="text-[10px] font-bold uppercase tracking-widest text-brass-200">
            Cryptographically Verified Repository
          </div>
          <h3 className="font-legal text-2xl font-medium leading-tight">
            Authoritative Indian IT &amp; Data Protection Statutes
          </h3>
          <p className="text-xs text-slate-300 leading-relaxed max-w-lg">
            Every source PDF and HTML statute is preserved verbatim with SHA-256 content addressing, official publication dates, and per-rule phased commencement tracking. Zero case law or unverified third-party summaries.
          </p>
        </div>
        <div className="md:col-span-5 h-44 md:h-full">
          <img
            src="/images/verified-corpus.png"
            alt="Verified statutory corpus seal with scales of justice and law volumes"
            className="w-full h-full object-cover"
          />
        </div>
      </div>

      <CommencementTimeline />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {documents.map((doc) => {
          const badge = badgeForStatus(doc.applicability_status)
          return (
            <div key={doc.doc_version_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-col gap-2.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="text-[10px] font-mono text-slate-400 uppercase">{doc.short_code}</span>
                  <h3 className="text-sm font-semibold text-navy-900 leading-snug">{doc.title}</h3>
                </div>
                <span className={`shrink-0 text-[10px] font-medium px-2 py-0.5 rounded border ${badge.cls}`}>
                  {badge.label}
                </span>
              </div>
              <div className="text-xs text-slate-600">{doc.version_label}</div>
              <div className="grid grid-cols-2 gap-2 text-[11px] text-slate-500 bg-slate-50 rounded-lg p-2.5 border border-slate-100">
                <div><strong className="text-slate-700">Published:</strong> {doc.publication_date || '—'}</div>
                <div><strong className="text-slate-700">Effective:</strong> {doc.effective_date || '—'}</div>
                <div><strong className="text-slate-700">Parsed:</strong> {doc.unit_count} {doc.doc_type === 'rules' ? 'rules' : 'sections'} ({doc.chunk_count} chunks)</div>
                <div><strong className="text-slate-700">Status:</strong> {doc.parse_status}</div>
              </div>
              <div className="text-[10px] font-mono text-slate-400 truncate" title={doc.sha256_hash}>
                SHA-256: {doc.sha256_hash}
              </div>
              {doc.amendment_notes && (
                <p className="text-[11px] text-slate-600 leading-relaxed">{doc.amendment_notes}</p>
              )}
              {doc.parse_warnings.length > 0 && (
                <div className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded p-2 space-y-1">
                  <div className="font-medium flex items-center gap-1">
                    <AlertTriangle className="w-3.5 h-3.5" /> Extraction Notice(s)
                  </div>
                  {doc.parse_warnings.map((w, i) => (
                    <div key={i}>• {w}</div>
                  ))}
                </div>
              )}
              <div className="mt-auto pt-2 border-t border-slate-100 flex items-center justify-between text-xs">
                <button
                  type="button"
                  onClick={() => onBrowseDoc(doc.doc_version_id)}
                  className="inline-flex items-center gap-1.5 text-navy-900 font-medium hover:underline"
                >
                  <BookOpen className="w-3.5 h-3.5" /> Browse sections
                </button>
                {doc.source_url && (
                  <a
                    href={doc.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-slate-500 hover:text-navy-900"
                  >
                    Official link <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
            </div>
          )
        })}
      </div>

      {/* Upload Form */}
      <form onSubmit={handleUpload} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-navy-900">
          <Upload className="w-4 h-4 text-brass-500" />
          Upload Amendment, Rule Set, or Legal Instrument (PDF / HTML, max 25 MB)
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          <input
            type="text"
            required
            placeholder="Document Title (e.g., IT Rules Amendment 2025)"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2"
          />
          <input
            type="text"
            required
            placeholder="Short Code (e.g., IT_RULES_AMEND_2025)"
            value={shortCode}
            onChange={(e) => setShortCode(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 font-mono"
          />
          <input
            type="text"
            placeholder="Version Label (e.g., G.S.R. 775(E))"
            value={versionLabel}
            onChange={(e) => setVersionLabel(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2"
          />
          <select
            value={docType}
            onChange={(e) => setDocType(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 bg-white"
          >
            <option value="act">Act</option>
            <option value="rules">Rules</option>
            <option value="amendment">Amendment</option>
            <option value="notification">Notification</option>
            <option value="uploaded">Other Legal Document</option>
          </select>
          <select
            value={applicability}
            onChange={(e) => setApplicability(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 bg-white"
          >
            <option value="UNVERIFIED_UPLOAD">Unverified Upload</option>
            <option value="ENACTED_COMMENCED">Enacted &amp; Commenced</option>
            <option value="PARTIALLY_COMMENCED">Partially Commenced</option>
            <option value="ENACTED_PENDING_COMMENCEMENT">Pending Commencement</option>
            <option value="DRAFT">Draft (Not Enforceable)</option>
            <option value="SUPERSEDED">Superseded</option>
          </select>
          <input
            type="text"
            placeholder="Issuer (e.g., MeitY)"
            value={issuer}
            onChange={(e) => setIssuer(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2"
          />
          <input
            type="url"
            placeholder="Official Source URL (optional)"
            value={sourceUrl}
            onChange={(e) => setSourceUrl(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 md:col-span-2"
          />
          <input
            type="file"
            required
            accept=".pdf,.html,.htm"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 bg-slate-50"
          />
        </div>
        <div className="flex items-center justify-between gap-3">
          <p className="text-[11px] text-slate-500">
            Uploaded files are treated as untrusted data: scripts stripped, magic bytes verified, SHA-256 deduplicated.
          </p>
          <button
            type="submit"
            disabled={uploading || !file}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-navy-900 text-white text-xs font-medium hover:bg-navy-800 disabled:opacity-50"
          >
            {uploading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Upload className="w-3.5 h-3.5" />}
            Validate &amp; Ingest
          </button>
        </div>
        {uploadMsg && (
          <div
            className={`p-2.5 rounded-lg text-xs border flex items-center gap-2 ${
              uploadMsg.kind === 'ok'
                ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                : 'bg-rose-50 border-rose-200 text-rose-800'
            }`}
          >
            {uploadMsg.kind === 'ok' ? <CheckCircle2 className="w-4 h-4" /> : <AlertTriangle className="w-4 h-4" />}
            {uploadMsg.text}
          </div>
        )}
      </form>
    </div>
  )
}
