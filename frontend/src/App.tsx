import { useEffect, useState, FormEvent } from 'react'
import {
  Activity,
  BarChart3,
  BookOpen,
  Edit3,
  FileSearch,
  FolderOpen,
  Loader2,
  Lock,
  LogOut,
  MessageSquarePlus,
  Pin,
  Plus,
  Printer,
  Scale,
  Search,
  Server,
  ShieldCheck,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { apiFetch, badgeForStatus, setCsrfToken, setUnauthorizedHandler } from './api'
import { LoginView } from './components/LoginView'
import { LibraryView } from './components/LibraryView'
import { SectionBrowserView } from './components/SectionBrowserView'
import { SectionViewer } from './components/SectionViewer'
import { EvaluationView } from './components/EvaluationView'
import { PinnedView } from './components/PinnedView'
import { SystemAndLogsView } from './components/SystemAndLogsView'
import { LegalBriefCard } from './components/LegalBriefCard'
import { CommandPalette } from './components/CommandPalette'
import { CommencementTimeline } from './components/CommencementTimeline'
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

const GUIDED_QUERIES = [
  {
    group: 'Commencement & Enforceability',
    query: 'When do Rule 4 and Rule 7 of the DPDP Rules, 2025 come into force?',
    tag: 'Phased Rules',
  },
  {
    group: 'Data Protection Liability',
    query: 'What does Section 43A of the IT Act, 2000 provide for failure to protect sensitive personal data?',
    tag: 'IT Act, 2000',
  },
  {
    group: 'Intermediary Safe Harbour',
    query: 'Compare Section 79 of the IT Act, 2000 with due diligence under Rule 3 of IT Rules, 2021.',
    tag: 'Cross-Statute',
  },
  {
    group: 'Safe Refusal Verification',
    query: 'Explain Section 999 of the IT Act, 2000 on autonomous AI.',
    tag: 'Should Decline',
  },
]

interface BriefPair {
  question: string
  answer: ThreadMessage
}

function pairMessages(messages: ThreadMessage[]): BriefPair[] {
  const pairs: BriefPair[] = []
  let lastQuestion = 'Research Inquiry'
  for (const m of messages) {
    if (m.role === 'user') {
      lastQuestion = m.content
    } else {
      pairs.push({ question: lastQuestion, answer: m })
    }
  }
  return pairs
}

export default function App() {
  const [authChecked, setAuthChecked] = useState(false)
  const [user, setUser] = useState<UserInfo | null>(null)
  const [sessionNotice, setSessionNotice] = useState<string | null>(null)
  const [tab, setTab] = useState<NavTab>('workspace')

  const [documents, setDocuments] = useState<CorpusDocument[]>([])
  const [browseDocVer, setBrowseDocVer] = useState<string | null>(null)

  const [matters, setMatters] = useState<Matter[]>([])
  const [activeMatterId, setActiveMatterId] = useState<string | null>(null)
  const [threads, setThreads] = useState<ThreadSummary[]>([])
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null)
  const [messages, setMessages] = useState<ThreadMessage[]>([])
  const [selectedMsgId, setSelectedMsgId] = useState<string | null>(null)
  const [selectedCitations, setSelectedCitations] = useState<Citation[]>([])
  const [activeSection, setActiveSection] = useState<SectionDetail | null>(null)
  const [loadingSection, setLoadingSection] = useState(false)

  const [newMatterTitle, setNewMatterTitle] = useState('')
  const [newThreadTitle, setNewThreadTitle] = useState('')
  const [question, setQuestion] = useState('')
  const [asking, setAsking] = useState(false)
  const [wsError, setWsError] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [paletteOpen, setPaletteOpen] = useState(false)
  const [searchHits, setSearchHits] = useState<Array<{ thread_id: string; matter_id: string; thread_title: string; matter_title: string; content: string }> | null>(null)

  // Global Ctrl+K / Cmd+K shortcut for instant legal command palette
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setPaletteOpen((prev) => !prev)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  useEffect(() => {
    setUnauthorizedHandler((reason) => {
      setUser(null)
      setMatters([])
      setThreads([])
      setMessages([])
      setActiveMatterId(null)
      setActiveThreadId(null)
      setSessionNotice(reason)
    })
    return () => setUnauthorizedHandler(null)
  }, [])

  useEffect(() => {
    apiFetch<{ user: UserInfo; csrf_token: string }>('/api/auth/me')
      .then((res) => {
        setCsrfToken(res.csrf_token)
        setUser(res.user)
        setSessionNotice(null)
      })
      .catch(() => setUser(null))
      .finally(() => setAuthChecked(true))
  }, [])

  async function loadCorpus() {
    try {
      const res = await apiFetch<{ documents: CorpusDocument[] }>('/api/documents')
      setDocuments(res.documents)
    } catch (err) {
      setWsError(err instanceof Error ? err.message : 'Unable to load legal corpus.')
    }
  }

  async function loadMatters() {
    try {
      const res = await apiFetch<{ matters: Matter[] }>('/api/matters')
      setMatters(res.matters)
      if (res.matters.length > 0 && !activeMatterId) {
        setActiveMatterId(res.matters[0].id)
      }
    } catch (err) {
      setWsError(err instanceof Error ? err.message : 'Unable to load legal matters.')
    }
  }

  async function loadThreads(matterId: string) {
    try {
      const res = await apiFetch<{ threads: ThreadSummary[] }>(`/api/matters/${matterId}/threads`)
      setThreads(res.threads)
      if (res.threads.length > 0) {
        setActiveThreadId((prev) => (res.threads.some((t) => t.id === prev) ? prev : res.threads[0].id))
      } else {
        setActiveThreadId(null)
        setMessages([])
        setSelectedCitations([])
        setSelectedMsgId(null)
      }
    } catch (err) {
      setWsError(err instanceof Error ? err.message : 'Unable to load research threads.')
    }
  }

  async function loadThreadDetail(threadId: string) {
    try {
      const res = await apiFetch<{ messages: ThreadMessage[] }>(`/api/threads/${threadId}`)
      setMessages(res.messages)
      const lastAsst = [...res.messages].reverse().find((m) => m.role === 'assistant')
      setSelectedMsgId(lastAsst?.id ?? null)
      setSelectedCitations(lastAsst?.citations ?? [])
      setActiveSection(null)
    } catch (err) {
      setWsError(err instanceof Error ? err.message : 'Unable to load research thread.')
    }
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
      setSelectedMsgId(null)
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
      // Session already expired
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
    if (!window.confirm(`Delete matter "${m.title}" and all associated research threads?`)) return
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
    if (!window.confirm(`Delete research thread "${t.title}"?`)) return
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
      const res = await apiFetch<{ citations: Citation[]; message_id: string }>(`/api/threads/${tid}/ask`, {
        method: 'POST',
        body: JSON.stringify({ question: q, top_k: 8 }),
      })
      setQuestion('')
      await loadThreadDetail(tid)
      setSelectedMsgId(res.message_id)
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
    } catch (err) {
      setWsError(err instanceof Error ? err.message : 'Could not load statutory provision.')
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
    try {
      const res = await apiFetch<{
        results: Array<{ thread_id: string; matter_id: string; thread_title: string; matter_title: string; content: string }>
      }>(`/api/workspace/search?q=${encodeURIComponent(searchQuery.trim())}`)
      setSearchHits(res.results)
    } catch (err) {
      setWsError(err instanceof Error ? err.message : 'Search failed.')
    }
  }

  if (!authChecked) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-100 text-slate-600 text-sm gap-2">
        <Loader2 className="w-4 h-4 animate-spin text-navy-900" /> Loading LexTrace AI…
      </div>
    )
  }

  if (!user) {
    return (
      <LoginView
        notice={sessionNotice}
        onAuthenticated={(u) => {
          setSessionNotice(null)
          setUser(u)
        }}
      />
    )
  }

  const totalUnits = documents.reduce((sum, d) => sum + (d.unit_count || 0), 0)
  const activeMatter = matters.find((m) => m.id === activeMatterId)
  const briefPairs = pairMessages(messages)

  const navItems: Array<{ id: NavTab; label: string; icon: typeof Scale }> = [
    { id: 'workspace', label: 'Research', icon: Scale },
    { id: 'library', label: 'Library', icon: BookOpen },
    { id: 'sections', label: 'Statute Index', icon: FileSearch },
    { id: 'pinned', label: 'Pinned Evidence', icon: Pin },
    { id: 'eval', label: 'Evaluation', icon: BarChart3 },
    { id: 'settings', label: 'System', icon: Server },
    { id: 'logs', label: 'Audit Logs', icon: Activity },
  ]

  return (
    <div className="min-h-screen flex flex-col bg-[#f1f4f8] text-slate-900">
      {/* Executive Navigation Bar */}
      <header className="h-14 bg-navy-950 text-white border-b border-navy-800 px-4 flex items-center justify-between gap-4 shrink-0 shadow-sm">
        <div className="flex items-center gap-3 shrink-0">
          <div className="w-8 h-8 rounded-md bg-brass-500/20 border border-brass-500/60 flex items-center justify-center">
            <Scale className="w-4 h-4 text-brass-100" />
          </div>
          <div className="hidden sm:block">
            <div className="text-sm font-semibold tracking-tight leading-none flex items-center gap-2">
              LexTrace AI
              <span className="text-[9px] uppercase tracking-wider px-1.5 py-0.5 rounded bg-emerald-500/20 border border-emerald-400/40 text-emerald-200 font-medium">
                Verified Corpus
              </span>
            </div>
            <div className="text-[10px] text-slate-400 mt-0.5">
              {documents.length} Official Statutes &amp; Rules · {totalUnits} Indexed Provisions
            </div>
          </div>
        </div>

        <nav className="flex items-center gap-0.5 overflow-x-auto h-full" aria-label="Primary navigation">
          {navItems.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`h-full px-3 text-xs font-medium inline-flex items-center gap-1.5 transition whitespace-nowrap border-b-2 ${
                tab === id
                  ? 'text-brass-100 border-brass-500 bg-navy-900/60'
                  : 'text-slate-300 border-transparent hover:text-white hover:bg-navy-900/40'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {label}
            </button>
          ))}
        </nav>

        <div className="flex items-center gap-2.5 shrink-0 text-xs">
          <button
            type="button"
            onClick={() => setPaletteOpen(true)}
            className="hidden lg:inline-flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-navy-900 hover:bg-navy-800 border border-navy-700/80 text-slate-300 hover:text-white text-[11px] transition"
            title="Open Command Palette (Ctrl+K)"
          >
            <Search className="w-3 h-3 text-brass-300" />
            <span>Quick Search</span>
            <kbd className="px-1.5 py-0.5 rounded bg-navy-950 border border-navy-700 text-[9.5px] font-mono text-slate-400">
              Ctrl K
            </kbd>
          </button>
          <span
            className="hidden xl:inline-flex items-center gap-1 px-2 py-1 rounded-full bg-emerald-500/15 border border-emerald-400/30 text-[10px] text-emerald-200 font-medium"
            title="Offline Hybrid ONNX retrieval — research queries remain on this machine"
          >
            <Lock className="w-2.5 h-2.5" /> Local
          </span>
          <div
            className="hidden md:flex items-center gap-2 pl-2 border-l border-navy-800"
            title={user.email}
          >
            <span className="w-7 h-7 rounded-full bg-brass-500/25 border border-brass-300/40 text-brass-100 text-[11px] font-bold flex items-center justify-center">
              {user.full_name.split(' ').map((p) => p[0]).join('').slice(0, 2).toUpperCase()}
            </span>
            <span className="text-slate-200 font-medium truncate max-w-[120px]">{user.full_name}</span>
          </div>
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

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        onNavigate={(nextTab) => setTab(nextTab)}
        onRunQuery={(q) => {
          setTab('workspace')
          void handleAsk(q)
        }}
        onOpenSection={(sectionId) => void openSection(sectionId)}
      />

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
          {/* Left Panel: Legal Matters & Research Threads */}
          <aside className="lg:col-span-3 bg-white border-r border-slate-200 p-4 flex flex-col gap-4 overflow-y-auto">
            <form onSubmit={handleWorkspaceSearch} className="flex gap-1.5">
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search saved research history…"
                className="flex-1 rounded-md border border-slate-300 px-2.5 py-1.5 text-xs focus:outline-none focus:border-navy-700"
              />
              <button
                type="submit"
                className="px-2.5 py-1.5 rounded-md bg-slate-100 hover:bg-slate-200 text-slate-700"
                aria-label="Search saved research"
              >
                <Search className="w-3.5 h-3.5" />
              </button>
            </form>

            {searchHits && (
              <div className="bg-slate-50 border border-slate-200 rounded-lg p-2.5 space-y-1.5 text-xs">
                <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                  <span>{searchHits.length} matching record(s)</span>
                  <button type="button" onClick={() => setSearchHits(null)} className="text-navy-700 hover:underline">
                    Clear
                  </button>
                </div>
                {searchHits.length === 0 ? (
                  <p className="text-[11px] text-slate-500 italic">No saved research matched your search.</p>
                ) : (
                  searchHits.map((h, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => {
                        setActiveMatterId(h.matter_id)
                        setActiveThreadId(h.thread_id)
                        setSearchHits(null)
                      }}
                      className="w-full text-left p-2 rounded hover:bg-white border border-transparent hover:border-slate-200"
                    >
                      <div className="font-medium text-navy-900 truncate">{h.thread_title}</div>
                      <div className="text-[10px] text-slate-500 truncate">{h.content}</div>
                    </button>
                  ))
                )}
              </div>
            )}

            {/* Legal Matters */}
            <div className="space-y-2">
              <div className="text-[10px] font-semibold uppercase tracking-widest text-slate-500 flex items-center gap-1.5">
                <FolderOpen className="w-3.5 h-3.5 text-brass-600" /> Client &amp; Legal Matters
              </div>
              <form onSubmit={handleCreateMatter} className="flex gap-1.5">
                <input
                  type="text"
                  value={newMatterTitle}
                  onChange={(e) => setNewMatterTitle(e.target.value)}
                  placeholder="Create new matter…"
                  className="flex-1 rounded-md border border-slate-300 px-2.5 py-1.5 text-xs focus:outline-none focus:border-navy-700"
                />
                <button
                  type="submit"
                  className="px-2.5 py-1.5 rounded-md bg-navy-900 hover:bg-navy-800 text-white"
                  aria-label="Create matter"
                >
                  <Plus className="w-3.5 h-3.5" />
                </button>
              </form>
              <div className="space-y-1 max-h-44 overflow-y-auto">
                {matters.length === 0 ? (
                  <p className="text-[11px] text-slate-400 italic px-1">
                    No matters created yet. Ask a question or create a matter above.
                  </p>
                ) : (
                  matters.map((m) => (
                    <div
                      key={m.id}
                      onClick={() => setActiveMatterId(m.id)}
                      className={`flex items-center justify-between gap-1 px-2.5 py-2 rounded-md text-xs border cursor-pointer transition ${
                        activeMatterId === m.id
                          ? 'bg-navy-900 text-white border-navy-900 font-medium'
                          : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
                      }`}
                    >
                      <span className="truncate flex-1">{m.title}</span>
                      <button
                        type="button"
                        onClick={(e) => { e.stopPropagation(); void handleRenameMatter(m) }}
                        className="opacity-70 hover:opacity-100 p-0.5"
                        aria-label="Rename matter"
                      >
                        <Edit3 className="w-3 h-3" />
                      </button>
                      <button
                        type="button"
                        onClick={(e) => { e.stopPropagation(); void handleDeleteMatter(m) }}
                        className="opacity-70 hover:opacity-100 p-0.5"
                        aria-label="Delete matter"
                      >
                        <Trash2 className="w-3 h-3" />
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>

            {/* Research Threads */}
            {activeMatterId && (
              <div className="space-y-2 border-t border-slate-200 pt-3">
                <div className="text-[10px] font-semibold uppercase tracking-widest text-slate-500 flex items-center gap-1.5">
                  <MessageSquarePlus className="w-3.5 h-3.5 text-brass-600" /> Research Threads
                </div>
                <form onSubmit={handleCreateThread} className="flex gap-1.5">
                  <input
                    type="text"
                    value={newThreadTitle}
                    onChange={(e) => setNewThreadTitle(e.target.value)}
                    placeholder="New research topic…"
                    className="flex-1 rounded-md border border-slate-300 px-2.5 py-1.5 text-xs focus:outline-none focus:border-navy-700"
                  />
                  <button
                    type="submit"
                    className="px-2.5 py-1.5 rounded-md bg-navy-800 hover:bg-navy-700 text-white"
                    aria-label="Create thread"
                  >
                    <Plus className="w-3.5 h-3.5" />
                  </button>
                </form>
                <div className="space-y-1 max-h-56 overflow-y-auto">
                  {threads.map((t) => (
                    <div
                      key={t.id}
                      onClick={() => setActiveThreadId(t.id)}
                      className={`flex items-center justify-between gap-1 px-2.5 py-2 rounded-md text-xs border cursor-pointer transition ${
                        activeThreadId === t.id
                          ? 'bg-brass-100 text-navy-950 border-brass-500/50 font-medium'
                          : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      <span className="truncate flex-1">{t.title}</span>
                      <button
                        type="button"
                        onClick={(e) => { e.stopPropagation(); void handleDeleteThread(t) }}
                        className="text-slate-400 hover:text-rose-600 p-0.5"
                        aria-label="Delete thread"
                      >
                        <Trash2 className="w-3 h-3" />
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Quick Corpus Status */}
            <div className="mt-auto pt-3 border-t border-slate-200 space-y-1.5 text-[11px] text-slate-600">
              <div className="text-[10px] font-semibold uppercase tracking-widest text-slate-400">
                Indexed Authority Scope
              </div>
              {documents.map((d) => (
                <div key={d.doc_version_id} className="flex items-center justify-between gap-2">
                  <span className="truncate text-slate-700">{d.short_code.replace(/_/g, ' ')}</span>
                  <span className="text-[10px] font-mono text-slate-500">{d.unit_count}</span>
                </div>
              ))}
              <p className="text-[10px] text-slate-400 pt-1 italic">
                Excludes case law, foreign laws, and unrelated statutes.
              </p>
            </div>
          </aside>

          {/* Main Panel: Legal Research Command Desk & Formal Briefs */}
          <main className="lg:col-span-5 p-5 flex flex-col gap-4 min-h-0 overflow-y-auto">
            {/* Search Command Bar — Designed like a Legal Research Engine, NOT a chat box */}
            <form
              onSubmit={(e) => { e.preventDefault(); void handleAsk() }}
              className="bg-white rounded-xl border border-slate-200 shadow-sm p-4 space-y-2.5"
            >
              <div className="flex items-center justify-between gap-2">
                <label
                  htmlFor="legal-query-input"
                  className="text-[11px] font-semibold uppercase tracking-widest text-navy-900 flex items-center gap-1.5"
                >
                  <Search className="w-3.5 h-3.5 text-brass-600" />
                  Statutory Research Query
                </label>
                {activeThreadId && (
                  <a
                    href={`/api/threads/${activeThreadId}/export`}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 text-[11px] px-2.5 py-1 rounded border border-slate-300 bg-slate-50 hover:bg-slate-100 text-navy-900 font-medium"
                  >
                    <Printer className="w-3 h-3" /> Export Printable Note
                  </a>
                )}
              </div>
              <textarea
                id="legal-query-input"
                rows={2}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Enter a statutory question, Act section, or Rule (e.g., Rule 4 vs Rule 7 of DPDP Rules, 2025)…"
                className="w-full resize-none rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm leading-snug focus:outline-none focus:ring-2 focus:ring-navy-700/20 focus:border-navy-700"
              />
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] text-slate-500 inline-flex items-center gap-1.5">
                  <ShieldCheck className="w-3.5 h-3.5 text-emerald-700" />
                  Deterministic citation verification · Zero unverified claims
                </span>
                <button
                  type="submit"
                  disabled={asking || question.trim().length < 3}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-xs font-semibold tracking-wide transition disabled:opacity-50"
                >
                  {asking ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5 text-brass-200" />}
                  Verify &amp; Retrieve
                </button>
              </div>
            </form>

            {wsError && (
              <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800 font-medium">
                {wsError}
              </div>
            )}

            {/* Empty State — Flagship Hero Desk + Guided Research + Live DPDP Timeline */}
            {briefPairs.length === 0 && !asking && (
              <div className="space-y-4 animate-fade-up">
                <div className="hero-navy-mesh text-white rounded-2xl p-6 card-elevated space-y-4 relative overflow-hidden">
                  <img
                    src="/images/hero-legal-ai.png"
                    alt=""
                    aria-hidden="true"
                    className="absolute inset-0 w-full h-full object-cover opacity-28 mix-blend-screen pointer-events-none select-none"
                  />
                  <div className="relative z-10 flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[10px] font-bold uppercase tracking-widest text-brass-200">
                      Authoritative Legal Intelligence Desk
                    </span>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-white/10 border border-white/15 text-emerald-200">
                      Hybrid BM25 + BGE ONNX
                    </span>
                  </div>
                  <div className="relative z-10">
                    <h2 className="font-legal text-2xl font-medium leading-tight tracking-tight">
                      {activeMatter ? activeMatter.title : 'Precision Statutory Research for Indian Cyber & Privacy Law'}
                    </h2>
                    <p className="text-xs text-slate-300 mt-1.5 leading-relaxed max-w-xl">
                      Every claim links to a deterministically verified quotation from official Gazette PDFs. Unsupported, out-of-scope, or nonexistent-section inquiries are explicitly declined.
                    </p>
                  </div>
                  <div className="brass-divider relative z-10" />
                  <div className="relative z-10 grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {GUIDED_QUERIES.map((g) => (
                      <button
                        key={g.query}
                        type="button"
                        onClick={() => void handleAsk(g.query)}
                        className="text-left p-3 rounded-xl border border-white/12 bg-white/7 hover:bg-white/12 hover:border-brass-300/50 transition flex flex-col gap-1 backdrop-blur-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[9.5px] font-bold uppercase tracking-wider text-brass-200">
                            {g.group}
                          </span>
                          <span
                            className={`text-[9px] font-semibold px-1.5 py-0.5 rounded border ${
                              g.tag === 'Should Decline'
                                ? 'bg-amber-400/20 text-amber-200 border-amber-300/40'
                                : 'bg-white/10 text-slate-200 border-white/15'
                            }`}
                          >
                            {g.tag}
                          </span>
                        </div>
                        <span className="text-xs text-white/95 leading-snug">{g.query}</span>
                      </button>
                    ))}
                  </div>
                </div>

                <CommencementTimeline />
              </div>
            )}

            {asking && (
              <div className="p-5 bg-white rounded-xl border border-slate-200 flex items-center gap-3 text-xs text-slate-700 shadow-sm">
                <Loader2 className="w-4 h-4 animate-spin text-navy-900 shrink-0" />
                <span>Searching statutory corpus (BM25 + Local ONNX BGE-small RRF) and verifying verbatim quotations…</span>
              </div>
            )}

            {/* Formal Legal Briefs (newest first so associates see latest answer immediately!) */}
            <div className="space-y-4">
              {[...briefPairs].reverse().map((pair) => (
                <LegalBriefCard
                  key={pair.answer.id}
                  queryText={pair.question}
                  message={pair.answer}
                  isSelected={selectedMsgId === pair.answer.id}
                  onSelect={() => {
                    setSelectedMsgId(pair.answer.id)
                    setSelectedCitations(pair.answer.citations)
                    setActiveSection(null)
                  }}
                  onOpenSection={(id) => void openSection(id)}
                />
              ))}
            </div>

            <footer className="mt-auto pt-2 text-center text-[10px] text-slate-500">
              Disclaimer: LexTrace AI is a legal research tool — not legal advice. Always confirm final citations and commencement dates against Official Gazette publications.
            </footer>
          </main>

          {/* Right Panel: Evidence Rail & Exact Full Statutory Viewer */}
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
                <div className="flex items-center justify-between border-b border-slate-200 pb-2.5">
                  <div className="text-[11px] font-semibold uppercase tracking-widest text-navy-900">
                    Supporting Evidence ({selectedCitations.length})
                  </div>
                  <span className="text-[10px] text-slate-500">Click to inspect full text</span>
                </div>

                {selectedCitations.length === 0 ? (
                  <div className="p-6 rounded-xl bg-slate-50 border border-dashed border-slate-300 text-center space-y-1.5">
                    <BookOpen className="w-6 h-6 text-slate-300 mx-auto" />
                    <p className="text-xs font-medium text-slate-600">No citations selected</p>
                    <p className="text-[11px] text-slate-500">
                      Submit a statutory query or select a brief to review exact verified citations, applicability status, and official source links.
                    </p>
                  </div>
                ) : (
                  selectedCitations.map((c, idx) => {
                    const badge = badgeForStatus(c.applicability_status)
                    return (
                      <button
                        key={`${c.section_id}-${idx}`}
                        type="button"
                        onClick={() => void openSection(c.section_id)}
                        className={`w-full text-left p-3.5 rounded-lg border transition hover:shadow-sm ${
                          c.is_endorsed
                            ? 'border-slate-200 bg-paper hover:border-navy-700'
                            : 'border-amber-200 bg-amber-50/60 hover:border-amber-400'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-navy-950">
                            {c.short_code} · {c.canonical_ref}
                          </span>
                          <span
                            className={`text-[10px] font-semibold px-1.5 py-0.5 rounded border ${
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
                                  ? 'Reference Only'
                                  : 'Failed'}
                          </span>
                        </div>
                        {c.title && <div className="text-[11px] text-slate-600 mt-1">{c.title}</div>}
                        <blockquote className="mt-2 text-[11.5px] leading-relaxed font-legal text-slate-700 border-l-2 border-brass-500 pl-2.5 line-clamp-4">
                          &ldquo;{c.quoted_text}&rdquo;
                        </blockquote>
                        <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                          <span className={`text-[10px] font-medium px-1.5 py-0.5 rounded border ${badge.cls}`}>
                            {badge.label}
                          </span>
                          {c.page_start && <span className="text-[10px] text-slate-500">p.{c.page_start}</span>}
                          <span className="text-[10px] text-navy-700 ml-auto font-semibold">
                            Inspect full text →
                          </span>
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
