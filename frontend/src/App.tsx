import { useEffect, useState, FormEvent } from 'react'
import {
  Activity,
  BarChart3,
  BookOpen,
  Clock,
  FolderOpen,
  Loader2,
  LogOut,
  MessageSquarePlus,
  Pin,
  Plus,
  Printer,
  Scale,
  Search,
  Server,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  FileSearch,
  Edit3,
} from 'lucide-react'
import { apiFetch, badgeForStatus, setCsrfToken } from './api'
import { LoginView } from './components/LoginView'
import { LibraryView } from './components/LibraryView'
import { SectionBrowserView } from './components/SectionBrowserView'
import { SectionViewer } from './components/SectionViewer'
import { EvaluationView } from './components/EvaluationView'
import { PinnedView } from './components/PinnedView'
import { SystemAndLogsView } from './components/SystemAndLogsView'
import type {
  Citation,
  CorpusDocument,
  Matter,
  SectionDetail,
  ThreadMessage,
  ThreadSummary,
  UserInfo,
} from './types'

type NavTab = 'workspace' | 'library' | 'sections' | 'pinned' | 'eval' | 'settings' | 'logs'

const QUICK_PROMPTS = [
  'What does Section 43A of the IT Act, 2000 provide?',
  'When do Rule 4 and Rule 7 of the DPDP Rules, 2025 come into force?',
  'What is intermediary safe harbour under Section 79 of the IT Act?',
  'Explain Section 999 of the IT Act, 2000.',
]

export default function App() {
  const [authChecked, setAuthChecked] = useState(false)
  const [user, setUser] = useState<UserInfo | null>(null)
  const [tab, setTab] = useState<NavTab>('workspace')

  const [documents, setDocuments] = useState<CorpusDocument[]>([])
  const [browseDocVer, setBrowseDocVer] = useState<string | null>(null)

  const [matters, setMatters] = useState<Matter[]>([])
  const [activeMatterId, setActiveMatterId] = useState<string | null>(null)
  const [threads, setThreads] = useState<ThreadSummary[]>([])
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null)
  const [messages, setMessages] = useState<ThreadMessage[]>([])
  const [selectedCitations, setSelectedCitations] = useState<Citation[]>([])
  const [activeSection, setActiveSection] = useState<SectionDetail | null>(null)
  const [loadingSection, setLoadingSection] = useState(false)

  const [newMatterTitle, setNewMatterTitle] = useState('')
  const [newThreadTitle, setNewThreadTitle] = useState('')
  const [question, setQuestion] = useState('')
  const [asking, setAsking] = useState(false)
  const [wsError, setWsError] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [searchHits, setSearchHits] = useState<Array<{ thread_id: string; matter_id: string; thread_title: string; matter_title: string; content: string }> | null>(null)

  // Check existing session on load
  useEffect(() => {
    apiFetch<{ user: UserInfo; csrf_token: string }>('/api/auth/me')
      .then((res) => {
        setCsrfToken(res.csrf_token)
        setUser(res.user)
      })
      .catch(() => setUser(null))
      .finally(() => setAuthChecked(true))
  }, [])

  async function loadCorpus() {
    const res = await apiFetch<{ documents: CorpusDocument[] }>('/api/documents')
    setDocuments(res.documents)
  }

  async function loadMatters() {
    const res = await apiFetch<{ matters: Matter[] }>('/api/matters')
    setMatters(res.matters)
    if (res.matters.length > 0 && !activeMatterId) {
      setActiveMatterId(res.matters[0].id)
    }
  }

  async function loadThreads(matterId: string) {
    const res = await apiFetch<{ threads: ThreadSummary[] }>(`/api/matters/${matterId}/threads`)
    setThreads(res.threads)
    if (res.threads.length > 0) {
      setActiveThreadId((prev) => (res.threads.some((t) => t.id === prev) ? prev : res.threads[0].id))
    } else {
      setActiveThreadId(null)
      setMessages([])
      setSelectedCitations([])
    }
  }

  async function loadThreadDetail(threadId: string) {
    const res = await apiFetch<{ messages: ThreadMessage[] }>(`/api/threads/${threadId}`)
    setMessages(res.messages)
    const lastAsst = [...res.messages].reverse().find((m) => m.role === 'assistant')
    setSelectedCitations(lastAsst?.citations ?? [])
    setActiveSection(null)
  }

  useEffect(() => {
    if (!user) return
    void loadCorpus()
    void loadMatters()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user])

  useEffect(() => {
    if (!user || !activeMatterId) {
      setThreads([])
      setActiveThreadId(null)
      setMessages([])
      setSelectedCitations([])
      setActiveSection(null)
      return
    }
    void loadThreads(activeMatterId)
  }, [user, activeMatterId])

  useEffect(() => {
    if (!user || !activeThreadId) return
    void loadThreadDetail(activeThreadId)
  }, [user, activeThreadId])

  async function handleLogout() {
    try {
      await apiFetch('/api/auth/logout', { method: 'POST' })
    } catch {
      // Ignore if session already expired
    }
    setCsrfToken('')
    setUser(null)
    setMatters([])
    setThreads([])
    setMessages([])
    setActiveMatterId(null)
    setActiveThreadId(null)
  }

  async function handleCreateMatter(e: FormEvent) {
    e.preventDefault()
    if (newMatterTitle.trim().length < 2) return
    setWsError(null)
    try {
      const created = await apiFetch<Matter>('/api/matters', {
        method: 'POST',
        body: JSON.stringify({ title: newMatterTitle.trim() }),
      })
      setNewMatterTitle('')
      await loadMatters()
      setActiveMatterId(created.id)
    } catch (err) {
      setWsError(err instanceof Error ? err.message : 'Failed to create matter.')
    }
  }

  async function handleRenameMatter(m: Matter) {
    const next = window.prompt('Rename legal matter:', m.title)
    if (!next || next.trim().length < 2) return
    setWsError(null)
    try {
      await apiFetch(`/api/matters/${m.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ title: next.trim(), description: m.description }),
      })
      await loadMatters()
    } catch (err) {
      setWsError(err instanceof Error ? err.message : 'Failed to rename matter.')
    }
  }

  async function handleDeleteMatter(m: Matter) {
    if (!window.confirm(`Delete matter "${m.title}" and all its threads?`)) return
    setWsError(null)
    try {
      await apiFetch(`/api/matters/${m.id}`, { method: 'DELETE' })
      if (activeMatterId === m.id) setActiveMatterId(null)
      await loadMatters()
    } catch (err) {
      setWsError(err instanceof Error ? err.message : 'Failed to delete matter.')
    }
  }

  async function handleCreateThread(e: FormEvent) {
    e.preventDefault()
    if (!activeMatterId || newThreadTitle.trim().length < 2) return
    setWsError(null)
    try {
      const created = await apiFetch<ThreadSummary>('/api/threads', {
        method: 'POST',
        body: JSON.stringify({ matter_id: activeMatterId, title: newThreadTitle.trim() }),
      })
      setNewThreadTitle('')
      await loadThreads(activeMatterId)
      setActiveThreadId(created.id)
    } catch (err) {
      setWsError(err instanceof Error ? err.message : 'Failed to create thread.')
    }
  }

  async function handleDeleteThread(t: ThreadSummary) {
    if (!window.confirm(`Delete thread "${t.title}"?`)) return
    setWsError(null)
    try {
      await apiFetch(`/api/threads/${t.id}`, { method: 'DELETE' })
      if (activeMatterId) await loadThreads(activeMatterId)
    } catch (err) {
      setWsError(err instanceof Error ? err.message : 'Failed to delete thread.')
    }
  }

  async function handleAsk(promptText?: string) {
    const q = (promptText ?? question).trim()
    if (q.length < 3) return
    setWsError(null)
    setAsking(true)
    try {
      let tid = activeThreadId
      if (!tid) {
        let mid = activeMatterId
        if (!mid) {
          const m = await apiFetch<Matter>('/api/matters', {
            method: 'POST',
            body: JSON.stringify({ title: 'General IT & DPDP Research' }),
          })
          mid = m.id
          setActiveMatterId(mid)
          await loadMatters()
        }
        const t = await apiFetch<ThreadSummary>('/api/threads', {
          method: 'POST',
          body: JSON.stringify({ matter_id: mid, title: q.slice(0, 60) }),
        })
        tid = t.id
        setActiveThreadId(tid)
        await loadThreads(mid)
      }
      const res = await apiFetch<{ citations: Citation[] }>(`/api/threads/${tid}/ask`, {
        method: 'POST',
        body: JSON.stringify({ question: q, top_k: 8 }),
      })
      setQuestion('')
      await loadThreadDetail(tid)
      setSelectedCitations(res.citations)
    } catch (err) {
      setWsError(err instanceof Error ? err.message : 'Research request failed.')
    } finally {
      setAsking(false)
    }
  }

  async function openSection(sectionId: string) {
    setLoadingSection(true)
    try {
      const sec = await apiFetch<SectionDetail>(`/api/sections/${encodeURIComponent(sectionId)}`)
      setActiveSection(sec)
    } finally {
      setLoadingSection(false)
    }
  }

  async function handleWorkspaceSearch(e: FormEvent) {
    e.preventDefault()
    if (searchQuery.trim().length < 2) {
      setSearchHits(null)
      return
    }
    const res = await apiFetch<{
      results: Array<{ thread_id: string; matter_id: string; thread_title: string; matter_title: string; content: string }>
    }>(`/api/workspace/search?q=${encodeURIComponent(searchQuery.trim())}`)
    setSearchHits(res.results)
  }

  if (!authChecked) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-slate-600 text-sm gap-2">
        <Loader2 className="w-4 h-4 animate-spin" /> Loading LexTrace AI…
      </div>
    )
  }

  if (!user) {
    return <LoginView onAuthenticated={(u) => setUser(u)} />
  }

  const navItems: Array<{ id: NavTab; label: string; icon: typeof Scale }> = [
    { id: 'workspace', label: 'Workspace', icon: Scale },
    { id: 'library', label: 'Library', icon: BookOpen },
    { id: 'sections', label: 'Sections', icon: FileSearch },
    { id: 'pinned', label: 'Pinned', icon: Pin },
    { id: 'eval', label: 'Evaluation', icon: BarChart3 },
    { id: 'settings', label: 'Settings', icon: Server },
    { id: 'logs', label: 'Logs', icon: Activity },
  ]

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      {/* Top Navigation */}
      <header className="h-14 bg-navy-950 text-white border-b border-navy-800 px-4 flex items-center justify-between gap-4 shrink-0">
        <div className="flex items-center gap-2.5 shrink-0">
          <div className="w-8 h-8 rounded-md bg-brass-500/20 border border-brass-500/50 flex items-center justify-center">
            <Scale className="w-4 h-4 text-brass-100" />
          </div>
          <div className="hidden sm:block">
            <div className="text-sm font-semibold leading-none">LexTrace AI</div>
            <div className="text-[10px] text-slate-400">Indian IT &amp; DPDP Research</div>
          </div>
        </div>

        <nav className="flex items-center gap-1 overflow-x-auto" aria-label="Primary navigation">
          {navItems.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`px-2.5 py-1.5 rounded-md text-xs font-medium inline-flex items-center gap-1.5 transition whitespace-nowrap ${
                tab === id
                  ? 'bg-navy-800 text-brass-100 border border-navy-700'
                  : 'text-slate-300 hover:bg-navy-900 hover:text-white border border-transparent'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {label}
            </button>
          ))}
        </nav>

        <div className="flex items-center gap-2.5 shrink-0 text-xs">
          <span className="hidden md:inline text-slate-300 truncate max-w-[140px]" title={user.email}>
            {user.full_name}
          </span>
          <button
            type="button"
            onClick={() => void handleLogout()}
            className="p-1.5 rounded-md hover:bg-navy-800 text-slate-300 hover:text-white"
            title="Sign out"
            aria-label="Sign out"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </header>

      {/* Active View */}
      {tab === 'library' && (
        <LibraryView
          documents={documents}
          onUploaded={() => void loadCorpus()}
          onBrowseDoc={(vid) => {
            setBrowseDocVer(vid)
            setTab('sections')
          }}
        />
      )}

      {tab === 'sections' && (
        <SectionBrowserView
          documents={documents}
          initialDocVersionId={browseDocVer}
          activeMatterId={activeMatterId}
        />
      )}

      {tab === 'pinned' && <PinnedView matters={matters} />}
      {tab === 'eval' && <EvaluationView />}
      {tab === 'settings' && <SystemAndLogsView tab="settings" />}
      {tab === 'logs' && <SystemAndLogsView tab="logs" />}

      {tab === 'workspace' && (
        <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 min-h-[calc(100vh-3.5rem)]">
          {/* Left Panel: Matters & Threads */}
          <aside className="lg:col-span-3 bg-white border-r border-slate-200 p-4 flex flex-col gap-4 overflow-y-auto">
            <form onSubmit={handleWorkspaceSearch} className="flex gap-1.5">
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search saved research…"
                className="flex-1 rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <button type="submit" className="px-2 py-1.5 rounded-md bg-slate-100 hover:bg-slate-200 text-slate-700" aria-label="Search research">
                <Search className="w-3.5 h-3.5" />
              </button>
            </form>

            {searchHits && (
              <div className="bg-slate-50 border border-slate-200 rounded-lg p-2.5 space-y-1.5 text-xs">
                <div className="flex items-center justify-between text-[10px] font-semibold uppercase text-slate-500">
                  <span>{searchHits.length} hit(s)</span>
                  <button type="button" onClick={() => setSearchHits(null)} className="text-navy-700">Clear</button>
                </div>
                {searchHits.map((h, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => {
                      setActiveMatterId(h.matter_id)
                      setActiveThreadId(h.thread_id)
                      setSearchHits(null)
                    }}
                    className="w-full text-left p-1.5 rounded hover:bg-white border border-transparent hover:border-slate-200"
                  >
                    <div className="font-medium text-navy-900 truncate">{h.thread_title}</div>
                    <div className="text-[10px] text-slate-500 truncate">{h.content}</div>
                  </button>
                ))}
              </div>
            )}

            {/* Matters */}
            <div className="space-y-2">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                <FolderOpen className="w-3.5 h-3.5" /> Legal Matters
              </div>
              <form onSubmit={handleCreateMatter} className="flex gap-1.5">
                <input
                  type="text"
                  value={newMatterTitle}
                  onChange={(e) => setNewMatterTitle(e.target.value)}
                  placeholder="New matter name…"
                  className="flex-1 rounded-md border border-slate-300 px-2.5 py-1 text-xs"
                />
                <button type="submit" className="px-2 py-1 rounded-md bg-navy-900 text-white" aria-label="Create matter">
                  <Plus className="w-3.5 h-3.5" />
                </button>
              </form>
              <div className="space-y-1 max-h-40 overflow-y-auto">
                {matters.map((m) => (
                  <div
                    key={m.id}
                    className={`flex items-center justify-between gap-1 px-2.5 py-1.5 rounded-md text-xs border cursor-pointer ${
                      activeMatterId === m.id
                        ? 'bg-navy-900 text-white border-navy-900'
                        : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
                    }`}
                    onClick={() => setActiveMatterId(m.id)}
                  >
                    <span className="truncate flex-1">{m.title}</span>
                    <button
                      type="button"
                      onClick={(e) => { e.stopPropagation(); void handleRenameMatter(m) }}
                      className="opacity-70 hover:opacity-100"
                      aria-label="Rename matter"
                    >
                      <Edit3 className="w-3 h-3" />
                    </button>
                    <button
                      type="button"
                      onClick={(e) => { e.stopPropagation(); void handleDeleteMatter(m) }}
                      className="opacity-70 hover:opacity-100"
                      aria-label="Delete matter"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            {/* Threads */}
            {activeMatterId && (
              <div className="space-y-2 border-t border-slate-200 pt-3">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                  <MessageSquarePlus className="w-3.5 h-3.5" /> Research Threads
                </div>
                <form onSubmit={handleCreateThread} className="flex gap-1.5">
                  <input
                    type="text"
                    value={newThreadTitle}
                    onChange={(e) => setNewThreadTitle(e.target.value)}
                    placeholder="New thread topic…"
                    className="flex-1 rounded-md border border-slate-300 px-2.5 py-1 text-xs"
                  />
                  <button type="submit" className="px-2 py-1 rounded-md bg-navy-800 text-white" aria-label="Create thread">
                    <Plus className="w-3.5 h-3.5" />
                  </button>
                </form>
                <div className="space-y-1 max-h-56 overflow-y-auto">
                  {threads.map((t) => (
                    <div
                      key={t.id}
                      onClick={() => setActiveThreadId(t.id)}
                      className={`flex items-center justify-between gap-1 px-2.5 py-1.5 rounded-md text-xs border cursor-pointer ${
                        activeThreadId === t.id
                          ? 'bg-brass-100 text-navy-950 border-brass-500/40 font-medium'
                          : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      <span className="truncate flex-1">{t.title}</span>
                      <button
                        type="button"
                        onClick={(e) => { e.stopPropagation(); void handleDeleteThread(t) }}
                        className="text-slate-400 hover:text-rose-600"
                        aria-label="Delete thread"
                      >
                        <Trash2 className="w-3 h-3" />
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="mt-auto pt-3 border-t border-slate-200 space-y-1">
              <div className="text-[10px] font-semibold uppercase text-slate-400">Quick Prompts</div>
              {QUICK_PROMPTS.map((qp) => (
                <button
                  key={qp}
                  type="button"
                  onClick={() => void handleAsk(qp)}
                  className="w-full text-left text-[11px] text-slate-600 hover:text-navy-900 hover:bg-slate-100 px-2 py-1 rounded truncate"
                >
                  {qp}
                </button>
              ))}
            </div>
          </aside>

          {/* Main Panel: Research Thread & Question Box */}
          <main className="lg:col-span-5 p-4 flex flex-col gap-3 min-h-0 overflow-y-auto">
            <div className="flex items-center justify-between gap-2">
              <div className="text-xs font-medium text-slate-500 truncate">
                {activeThreadId ? 'Saved Research Thread' : 'Ask a question to start a new thread'}
              </div>
              {activeThreadId && (
                <a
                  href={`/api/threads/${activeThreadId}/export`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-md border border-slate-300 bg-white hover:bg-slate-50 text-navy-900 font-medium"
                >
                  <Printer className="w-3.5 h-3.5" /> Printable Note
                </a>
              )}
            </div>

            {wsError && (
              <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">
                {wsError}
              </div>
            )}

            <div className="flex-1 space-y-3 overflow-y-auto pr-1">
              {messages.length === 0 && !asking && (
                <div className="h-56 flex flex-col items-center justify-center text-center bg-white rounded-xl border border-dashed border-slate-300 p-6">
                  <Scale className="w-8 h-8 text-slate-300 mb-2" />
                  <p className="text-sm font-medium text-slate-700">Cited Indian IT &amp; DPDP Research</p>
                  <p className="text-xs text-slate-500 mt-1 max-w-xs">
                    Hybrid retrieval (Explicit Ref + FTS5 BM25 + Local ONNX BGE-small RRF) with deterministic citation verification and honest refusals.
                  </p>
                </div>
              )}

              {messages.map((msg) =>
                msg.role === 'user' ? (
                  <div key={msg.id} className="bg-navy-900 text-white rounded-xl px-4 py-3 text-sm shadow-sm">
                    {msg.content}
                  </div>
                ) : (
                  <article
                    key={msg.id}
                    onClick={() => {
                      setSelectedCitations(msg.citations)
                      setActiveSection(null)
                    }}
                    className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden cursor-pointer hover:border-navy-700/50 transition"
                  >
                    <div
                      className={`px-3.5 py-2 border-b text-[11px] font-medium flex items-center justify-between ${
                        msg.status === 'refused'
                          ? 'bg-amber-50 border-amber-200 text-amber-900'
                          : 'bg-slate-50 border-slate-200 text-navy-900'
                      }`}
                    >
                      <span className="inline-flex items-center gap-1.5">
                        {msg.status === 'refused' ? (
                          <><ShieldAlert className="w-3.5 h-3.5" /> Refused ({msg.refusal_reason})</>
                        ) : (
                          <><ShieldCheck className="w-3.5 h-3.5 text-emerald-600" /> {msg.mode_used === 'extractive' ? 'Extractive Mode · Verified' : `Grounded (${msg.mode_used})`}</>
                        )}
                      </span>
                      <span className="font-mono text-[10px] text-slate-500 inline-flex items-center gap-1">
                        <Clock className="w-3 h-3" /> {msg.latency_ms ?? 0} ms
                      </span>
                    </div>
                    <div className="p-4 text-xs leading-relaxed font-legal whitespace-pre-line text-slate-800">
                      {msg.content}
                    </div>
                    {msg.citations.length > 0 && (
                      <div className="px-4 pb-3 text-[11px] text-navy-700 font-medium">
                        {msg.citations.length} citation(s) — click to inspect →
                      </div>
                    )}
                  </article>
                ),
              )}

              {asking && (
                <div className="p-4 bg-white rounded-xl border border-slate-200 flex items-center gap-2 text-xs text-slate-600">
                  <Loader2 className="w-4 h-4 animate-spin text-navy-700" />
                  Running hybrid retrieval, bounded tool checks, and citation verification…
                </div>
              )}
            </div>

            <form
              onSubmit={(e) => { e.preventDefault(); void handleAsk() }}
              className="bg-white rounded-xl border border-slate-200 p-3 shadow-sm"
            >
              <textarea
                rows={2}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask a legal research question or follow-up…"
                className="w-full resize-none text-sm focus:outline-none"
              />
              <div className="mt-2 flex items-center justify-between">
                <span className="text-[10px] text-slate-400">Research tool only — verify final citations against Gazette originals.</span>
                <button
                  type="submit"
                  disabled={asking || question.trim().length < 3}
                  className="px-4 py-1.5 rounded-lg bg-navy-900 text-white text-xs font-medium hover:bg-navy-800 disabled:opacity-50"
                >
                  Ask
                </button>
              </div>
            </form>
          </main>

          {/* Right Panel: Citations & Exact Section Viewer */}
          <aside className="lg:col-span-4 bg-white border-l border-slate-200 p-4 overflow-y-auto">
            {activeSection || loadingSection ? (
              <SectionViewer
                section={activeSection}
                loading={loadingSection}
                activeMatterId={activeMatterId}
                onClose={() => setActiveSection(null)}
                onOpenSection={(id) => void openSection(id)}
              />
            ) : (
              <div className="space-y-3">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Citations &amp; Supporting Evidence ({selectedCitations.length})
                </div>
                {selectedCitations.length === 0 ? (
                  <p className="text-xs text-slate-400">
                    Select any answer or submit a question to inspect verified citations and verbatim statutory text.
                  </p>
                ) : (
                  selectedCitations.map((c, idx) => {
                    const badge = badgeForStatus(c.applicability_status)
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
                              c.is_endorsed && c.verification_status.startsWith('verified')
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
                          <span className={`text-[10px] px-1.5 py-0.5 rounded border ${badge.cls}`}>{badge.label}</span>
                          {c.page_start && <span className="text-[10px] text-slate-500">p.{c.page_start}</span>}
                          <span className="text-[10px] text-navy-700 ml-auto font-medium">Open full text →</span>
                        </div>
                      </button>
                    )
                  })
                )}
              </div>
            )}
          </aside>
        </div>
      )}
    </div>
  )
}
