import { useState, FormEvent } from 'react'
import { Scale, Lock, Loader2, ShieldCheck, CheckCircle2, FileCheck2, Cpu } from 'lucide-react'
import { apiFetch, setCsrfToken } from '../api'
import type { UserInfo } from '../types'

interface Props {
  onAuthenticated: (user: UserInfo) => void
  notice?: string | null
}

export function LoginView({ onAuthenticated, notice }: Props) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('associate@lextrace.local')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const endpoint = mode === 'login' ? '/api/auth/login' : '/api/auth/register'
      const body = mode === 'login' ? { email, password } : { email, password, full_name: fullName }
      const res = await apiFetch<{ user: UserInfo; csrf_token: string }>(endpoint, {
        method: 'POST',
        body: JSON.stringify(body),
      })
      setCsrfToken(res.csrf_token)
      onAuthenticated(res.user)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-12 bg-[#eef1f6]">
      {/* Left Executive Showcase Panel */}
      <section className="hidden lg:flex lg:col-span-7 hero-navy-mesh text-white p-12 flex-col justify-between relative overflow-hidden">
        <img
          src="/images/hero-legal-ai.png"
          alt="LexTrace AI floating statutory layers and verified citation network"
          className="absolute inset-0 w-full h-full object-cover opacity-35 mix-blend-screen pointer-events-none select-none"
        />
        <div className="relative z-10 flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-brass-500/20 border border-brass-300/40 flex items-center justify-center shadow-lg">
            <Scale className="w-5 h-5 text-brass-200" />
          </div>
          <div>
            <div className="text-base font-bold tracking-tight">LexTrace AI</div>
            <div className="text-[11px] text-brass-200/85 tracking-wider uppercase">
              Legal Intelligence Platform
            </div>
          </div>
        </div>

        <div className="relative z-10 max-w-xl space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/15 text-[11px] font-medium text-brass-100">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-300" />
            Authoritative Indian IT &amp; Data Protection Law Corpus
          </div>

          <h1 className="font-legal text-4xl xl:text-5xl font-medium leading-[1.12] tracking-tight text-white">
            Every legal claim traced to <span className="text-brass-300 italic">exact, verifiable</span> statutory text.
          </h1>

          <p className="text-sm text-slate-300 leading-relaxed max-w-lg">
            Engineered for law-firm associates who cannot tolerate hallucinated sections or misquoted rules.
            Hybrid retrieval fused with deterministic quotation verification and honest refusal guardrails.
          </p>

          <div className="brass-divider w-64" />

          {/* Verified Real Corpus Metrics */}
          <div className="grid grid-cols-3 gap-4 pt-1">
            {[
              { value: '4', label: 'Official Statutes & Rules' },
              { value: '201', label: 'Verified Sections & Rules' },
              { value: '0%', label: 'Unsupported Citation Rate' },
            ].map((s) => (
              <div key={s.label} className="rounded-xl bg-white/6 border border-white/10 p-3.5 backdrop-blur-xs">
                <div className="text-2xl font-bold text-brass-200 font-mono">{s.value}</div>
                <div className="text-[11px] text-slate-300 mt-0.5 leading-tight">{s.label}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="relative z-10 grid grid-cols-3 gap-3 text-[11px] text-slate-300 border-t border-white/10 pt-5">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-300 shrink-0" />
            <span>Argon2id + CSRF + Isolation</span>
          </div>
          <div className="flex items-center gap-2">
            <FileCheck2 className="w-4 h-4 text-brass-300 shrink-0" />
            <span>SHA-256 Gazette Integrity</span>
          </div>
          <div className="flex items-center gap-2">
            <Cpu className="w-4 h-4 text-sky-300 shrink-0" />
            <span>Local ONNX BGE-small</span>
          </div>
        </div>
      </section>

      {/* Right Sign-In Form */}
      <section className="lg:col-span-5 flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md bg-white rounded-2xl border border-slate-200/90 card-elevated overflow-hidden animate-fade-up">
          <div className="px-7 pt-7 pb-5 border-b border-slate-100">
            <div className="lg:hidden flex items-center gap-2.5 mb-4">
              <div className="w-9 h-9 rounded-lg bg-navy-950 flex items-center justify-center">
                <Scale className="w-4 h-4 text-brass-200" />
              </div>
              <div className="text-base font-bold text-navy-950">LexTrace AI</div>
            </div>
            <div className="text-[10px] font-bold uppercase tracking-widest text-brass-600">
              Associate Portal
            </div>
            <h2 className="text-xl font-semibold text-navy-950 mt-1">
              {mode === 'login' ? 'Sign in to Research Desk' : 'Create Associate Account'}
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              Authenticated workspace with private matters, pinned evidence &amp; audit trails.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="p-7 space-y-4">
            <div className="flex rounded-lg bg-slate-100 p-1 text-xs font-semibold">
              <button
                type="button"
                onClick={() => { setMode('login'); setError(null) }}
                className={`flex-1 py-1.5 rounded-md transition ${
                  mode === 'login' ? 'bg-white shadow-sm text-navy-950' : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => { setMode('register'); setError(null); setEmail('') }}
                className={`flex-1 py-1.5 rounded-md transition ${
                  mode === 'register' ? 'bg-white shadow-sm text-navy-950' : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                Register
              </button>
            </div>

            {notice && (
              <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900 font-medium">
                {notice}
              </div>
            )}

            {error && (
              <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800 font-medium">
                {error}
              </div>
            )}

            {mode === 'register' && (
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">Full Name</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Adv. Priya Nair"
                  className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-navy-700/20 focus:border-navy-700"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">Work Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-navy-700/20 focus:border-navy-700"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">Password</label>
              <input
                type="password"
                required
                minLength={mode === 'register' ? 8 : 6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={mode === 'register' ? 'Minimum 8 characters' : 'Enter password'}
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-navy-700/20 focus:border-navy-700"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-sm font-semibold flex items-center justify-center gap-2 transition shadow-sm disabled:opacity-50"
            >
              {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Lock className="w-4 h-4 text-brass-200" />}
              {mode === 'login' ? 'Access Legal Workspace' : 'Create Account'}
            </button>

            <div className="pt-4 border-t border-slate-100 text-[11px] text-slate-500 space-y-1.5">
              <div className="rounded-lg bg-slate-50 border border-slate-200 p-2.5 space-y-0.5">
                <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Demo Seed Credentials</div>
                <div className="font-mono text-[11px] text-navy-900">associate@lextrace.local</div>
                <div className="font-mono text-[11px] text-slate-700">ChangeMe!LexTrace2026</div>
              </div>
              <p className="text-[10.5px] italic text-slate-400">
                Professional research tool — not a substitute for independent legal advice.
              </p>
            </div>
          </form>
        </div>
      </section>
    </div>
  )
}
