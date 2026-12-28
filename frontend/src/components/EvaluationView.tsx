import { useEffect, useState } from 'react'
import { Play, CheckCircle2, XCircle, Loader2, BarChart3, ShieldCheck } from 'lucide-react'
import { apiFetch } from '../api'
import type { EvalResultRow, EvalRun } from '../types'

function MetricRing({
  label,
  value,
  sub,
  tone = 'emerald',
}: {
  label: string
  value: number
  sub: string
  tone?: 'emerald' | 'navy' | 'brass'
}) {
  const radius = 30
  const circ = 2 * Math.PI * radius
  const clamped = Math.max(0, Math.min(100, value))
  const offset = circ - (clamped / 100) * circ
  const stroke =
    tone === 'emerald' ? '#059669' : tone === 'brass' ? '#b89352' : '#0d1d36'

  return (
    <div className="bg-white rounded-2xl border border-slate-200/90 card-elevated p-4 flex items-center gap-4">
      <div className="relative w-18 h-18 shrink-0">
        <svg viewBox="0 0 76 76" className="w-full h-full -rotate-90">
          <circle cx="38" cy="38" r={radius} fill="none" stroke="#e2e8f0" strokeWidth="7" />
          <circle
            cx="38"
            cy="38"
            r={radius}
            fill="none"
            stroke={stroke}
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={circ}
            strokeDashoffset={offset}
            className="transition-all duration-700"
          />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center text-xs font-bold font-mono text-navy-950">
          {value.toFixed(0)}%
        </div>
      </div>
      <div className="min-w-0">
        <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{label}</div>
        <div className="text-xl font-bold text-navy-950 font-mono leading-tight mt-0.5">
          {value.toFixed(1)}%
        </div>
        <div className="text-[10.5px] text-slate-400 mt-0.5 truncate">{sub}</div>
      </div>
    </div>
  )
}

export function EvaluationView() {
  const [runs, setRuns] = useState<EvalRun[]>([])
  const [activeRun, setActiveRun] = useState<EvalRun | null>(null)
  const [results, setResults] = useState<EvalResultRow[]>([])
  const [running, setRunning] = useState(false)
  const [progress, setProgress] = useState<{
    dataset: string
    completed: number
    total: number
    currentQ: string | null
    elapsed: number
  } | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function loadRuns() {
    try {
      const res = await apiFetch<{ runs: EvalRun[] }>('/api/eval/runs')
      setRuns(res.runs)
      if (res.runs.length > 0 && !activeRun) {
        await openRun(res.runs[0].id!)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load evaluation history.')
    }
  }

  async function openRun(runId: string) {
    try {
      const res = await apiFetch<{ run: EvalRun; results: EvalResultRow[] }>(`/api/eval/runs/${runId}`)
      setActiveRun(res.run)
      setResults(res.results)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load evaluation run details.')
    }
  }

  async function triggerRun(dataset: 'dataset_40' | 'holdout_unseen') {
    setRunning(true)
    setError(null)
    setProgress({ dataset, completed: 0, total: dataset === 'dataset_40' ? 40 : 10, currentQ: null, elapsed: 0 })
    try {
      const started = await apiFetch<{ job_id: string; total: number }>(`/api/eval/start?dataset=${dataset}`, {
        method: 'POST',
      })
      const deadline = Date.now() + 8 * 60 * 1000 // 8 min max safety poll cap
      while (Date.now() < deadline) {
        await new Promise((resolve) => setTimeout(resolve, 1000))
        const job = await apiFetch<{
          status: 'running' | 'completed' | 'failed'
          completed: number
          total: number
          current_question_id: string | null
          elapsed_seconds: number
          error: string | null
          result: (EvalRun & { results: EvalResultRow[] }) | null
        }>(`/api/eval/jobs/${started.job_id}`)

        setProgress({
          dataset,
          completed: job.completed,
          total: job.total,
          currentQ: job.current_question_id,
          elapsed: job.elapsed_seconds,
        })

        if (job.status === 'completed' && job.result) {
          setActiveRun(job.result)
          setResults(job.result.results)
          await loadRuns()
          return
        }
        if (job.status === 'failed') {
          throw new Error(job.error || 'Evaluation job failed.')
        }
      }
      throw new Error('Evaluation timed out waiting for completion.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Evaluation failed.')
    } finally {
      setRunning(false)
      setProgress(null)
    }
  }

  useEffect(() => {
    void loadRuns()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Compute real per-category pass rates directly from loaded results
  const categoryStats = Object.entries(
    results.reduce<Record<string, { total: number; passed: number }>>((acc, row) => {
      if (!acc[row.category]) acc[row.category] = { total: 0, passed: 0 }
      acc[row.category].total += 1
      if (row.citation_hit && row.refusal_match) acc[row.category].passed += 1
      return acc
    }, {}),
  )

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6 animate-fade-up">
      {/* Hero Banner */}
      <div className="hero-navy-mesh text-white rounded-2xl p-6 card-elevated flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-widest text-brass-200">
            <ShieldCheck className="w-3.5 h-3.5" /> Live Benchmark Suite · Zero Hardcoded Scores
          </div>
          <h2 className="text-xl font-semibold tracking-tight flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-brass-300" />
            Citation Verification &amp; Evaluation Dashboard
          </h2>
          <p className="text-xs text-slate-300 max-w-xl">
            Executes the real retrieval + verification pipeline on every run. CEHPOINT minimum floor: 80% citation accuracy.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={running}
            onClick={() => void triggerRun('dataset_40')}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-brass-500 hover:bg-brass-600 text-navy-950 text-xs font-bold transition disabled:opacity-50"
          >
            {running ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
            Run 40-Q Benchmark
          </button>
          <button
            type="button"
            disabled={running}
            onClick={() => void triggerRun('holdout_unseen')}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-white/10 hover:bg-white/20 border border-white/20 text-white text-xs font-semibold transition disabled:opacity-50"
          >
            Run 10-Q Holdout
          </button>
        </div>
      </div>

      {running && progress && (
        <div className="bg-white rounded-2xl border border-navy-200 card-elevated p-5 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="inline-flex items-center gap-2 font-semibold text-navy-950">
              <Loader2 className="w-4 h-4 animate-spin text-brass-600" />
              Running live {progress.dataset === 'dataset_40' ? '40-Question Benchmark' : '10-Question Holdout'}…
            </span>
            <span className="font-mono text-slate-600">
              {progress.completed}/{progress.total}
              {progress.currentQ ? ` · last: ${progress.currentQ}` : ''}
              {` · ${progress.elapsed.toFixed(1)}s`}
            </span>
          </div>
          <div className="h-2.5 rounded-full bg-slate-100 overflow-hidden">
            <div
              className="h-full rounded-full bg-gradient-to-r from-navy-900 to-brass-500 transition-all duration-300"
              style={{ width: `${progress.total ? Math.max(4, (progress.completed / progress.total) * 100) : 4}%` }}
            />
          </div>
          <p className="text-[11px] text-slate-500">
            Running in background so proxy timeouts never interrupt evaluation. Every question executes the real retrieval and citation verification pipeline.
          </p>
        </div>
      )}

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800 font-medium">{error}</div>
      )}

      {activeRun && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <MetricRing
              label="Citation Accuracy"
              value={activeRun.citation_accuracy}
              sub="Min 80% · Target ≥95%"
              tone="emerald"
            />
            <MetricRing
              label="Retrieval Recall"
              value={activeRun.retrieval_recall}
              sub={`Cit. Recall: ${activeRun.citation_recall.toFixed(1)}%`}
              tone="navy"
            />
            <MetricRing
              label="Refusal Accuracy"
              value={activeRun.refusal_accuracy}
              sub={`False Accept: ${activeRun.false_acceptance_rate.toFixed(1)}%`}
              tone="brass"
            />
            <MetricRing
              label="Verified Quote Rate"
              value={100 - activeRun.unsupported_citation_rate}
              sub={`Avg ${activeRun.avg_latency_ms}ms / p95 ${activeRun.p95_latency_ms}ms`}
              tone="emerald"
            />
          </div>

          {/* Live Category Breakdown + Run Selector */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="lg:col-span-8 bg-white rounded-2xl border border-slate-200/90 card-elevated p-5 space-y-3">
              <div className="text-xs font-bold uppercase tracking-wider text-navy-950">
                Measured Accuracy by Question Category
              </div>
              <div className="space-y-2.5">
                {categoryStats.map(([cat, st]) => {
                  const pct = st.total ? (st.passed / st.total) * 100 : 0
                  return (
                    <div key={cat} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-slate-700 capitalize">{cat.replace(/_/g, ' ')}</span>
                        <span className="font-mono text-navy-900 font-semibold">
                          {st.passed}/{st.total} ({pct.toFixed(0)}%)
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-navy-900 to-brass-500 transition-all duration-500"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>

            <div className="lg:col-span-4 bg-white rounded-2xl border border-slate-200/90 card-elevated p-5 flex flex-col justify-between gap-4">
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-500">Verdict</span>
                  {activeRun.passed ? (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 text-xs font-bold">
                      <CheckCircle2 className="w-3.5 h-3.5" /> PASS
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-rose-50 text-rose-800 border border-rose-200 text-xs font-bold">
                      <XCircle className="w-3.5 h-3.5" /> FAIL
                    </span>
                  )}
                </div>
                <div className="text-sm font-bold text-navy-950">{activeRun.dataset_name}</div>
                <div className="text-xs text-slate-600 space-y-1 font-mono bg-slate-50 rounded-lg p-3 border border-slate-100">
                  <div>Mode: {activeRun.mode_used}</div>
                  <div>Precision: {activeRun.citation_precision.toFixed(2)}%</div>
                  <div>Unsupported: {activeRun.unsupported_citation_rate.toFixed(2)}%</div>
                  <div>p95 Latency: {activeRun.p95_latency_ms} ms</div>
                </div>
              </div>
              <div>
                <label className="block text-[10px] font-bold uppercase tracking-wider text-slate-500 mb-1">
                  Run History
                </label>
                <select
                  value={activeRun.id || activeRun.run_id || ''}
                  onChange={(e) => void openRun(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
                >
                  {runs.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.dataset_name} — {r.citation_accuracy}% ({r.mode_used})
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200/90 card-elevated overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase text-[10px] tracking-wider">
                <tr>
                  <th className="px-4 py-3">ID</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Question</th>
                  <th className="px-4 py-3">Expected</th>
                  <th className="px-4 py-3">Measured Result</th>
                  <th className="px-4 py-3 text-right">Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {results.map((row) => (
                  <tr key={row.question_id} className="hover:bg-slate-50/80 transition">
                    <td className="px-4 py-2.5 font-mono font-bold text-navy-900">{row.question_id}</td>
                    <td className="px-4 py-2.5 text-slate-500 capitalize">{row.category.replace(/_/g, ' ')}</td>
                    <td className="px-4 py-2.5 max-w-xs text-slate-800">{row.question_text}</td>
                    <td className="px-4 py-2.5 font-mono text-[10px] text-slate-600">
                      {row.expected_refusal ? 'DECLINE / REFUSAL' : row.expected_refs.join(', ')}
                    </td>
                    <td className="px-4 py-2.5">
                      {row.citation_hit && row.refusal_match ? (
                        <span className="inline-flex items-center gap-1 text-emerald-700 font-medium">
                          <CheckCircle2 className="w-3.5 h-3.5 shrink-0" /> {row.notes}
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-rose-700 font-medium">
                          <XCircle className="w-3.5 h-3.5 shrink-0" /> {row.notes}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-slate-500 text-right">{row.latency_ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {!activeRun && !running && (
        <div className="bg-white rounded-2xl border border-dashed border-slate-300 p-12 text-center text-sm text-slate-500">
          No evaluation runs recorded yet. Click <strong>Run 40-Q Benchmark</strong> to execute the live pipeline.
        </div>
      )}
    </div>
  )
}
