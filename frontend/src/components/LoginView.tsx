import { useState, FormEvent } from 'react'
import { Scale, Lock, Loader2, ShieldCheck } from 'lucide-react'
import { apiFetch, setCsrfToken } from '../api'
import type { UserInfo } from '../types'

interface Props {
  onAuthenticated: (user: UserInfo) => void
}

export function LoginView({ onAuthenticated }: Props) {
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
    <div className="min-h-screen bg-gradient-to-br from-navy-950 via-navy-900 to-slate-900 flex items-center justify-center p-6">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden">
        <div className="bg-navy-950 px-7 py-6 text-white border-b border-navy-800">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-brass-500/20 border border-brass-500/50 flex items-center justify-center">
              <Scale className="w-5 h-5 text-brass-100" />
            </div>
            <div>
              <h1 className="text-lg font-semibold tracking-tight">LexTrace AI</h1>
              <p className="text-xs text-slate-300">Cited Research · Indian IT &amp; Data Protection Law</p>
            </div>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="p-7 space-y-4">
          <div className="flex rounded-lg bg-slate-100 p-1 text-xs font-medium">
            <button
              type="button"
              onClick={() => { setMode('login'); setError(null) }}
              className={`flex-1 py-1.5 rounded-md transition ${mode === 'login' ? 'bg-white shadow text-navy-900' : 'text-slate-600'}`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => { setMode('register'); setError(null); setEmail('') }}
              className={`flex-1 py-1.5 rounded-md transition ${mode === 'register' ? 'bg-white shadow text-navy-900' : 'text-slate-600'}`}
            >
              Create Account
            </button>
          </div>

          {error && (
            <div className="p-2.5 rounded-md bg-rose-50 border border-rose-200 text-xs text-rose-800">
              {error}
            </div>
          )}

          {mode === 'register' && (
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Adv. Priya Nair"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-navy-700/30 focus:border-navy-700"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Work Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-navy-700/30 focus:border-navy-700"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Password</label>
            <input
              type="password"
              required
              minLength={mode === 'register' ? 8 : 6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={mode === 'register' ? 'Minimum 8 characters' : 'Enter password'}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-navy-700/30 focus:border-navy-700"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-sm font-medium flex items-center justify-center gap-2 transition disabled:opacity-50"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Lock className="w-4 h-4" />}
            {mode === 'login' ? 'Sign In to Workspace' : 'Create Associate Account'}
          </button>

          <div className="pt-3 border-t border-slate-100 text-[11px] text-slate-500 space-y-1">
            <div className="flex items-center gap-1.5 text-slate-600 font-medium">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
              Argon2id + HttpOnly Session + CSRF Protected
            </div>
            <p>
              Demo seed account (configured in <code className="bg-slate-100 px-1 rounded">.env</code>):{' '}
              <span className="font-mono">associate@lextrace.local</span> /{' '}
              <span className="font-mono">ChangeMe!LexTrace2026</span>
            </p>
            <p className="italic">Research tool only — does not constitute legal advice.</p>
          </div>
        </form>
      </div>
    </div>
  )
}
