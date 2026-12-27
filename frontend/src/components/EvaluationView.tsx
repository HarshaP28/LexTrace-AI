import { useEffect, useState } from 'react'
import { Play, CheckCircle2, XCircle, Loader2, BarChart3 } from 'lucide-react'
import { apiFetch } from '../api'
import type { EvalResultRow, EvalRun } from '../types'

export function EvaluationView() {
  const [runs, setRuns] = useState<EvalRun[]>([])
  const [activeRun, setActiveRun] = useState<EvalRun | null>(null)
  const [results, setResults] = useState<EvalResultRow[]>([])
  const [running, setRunning] = useState(false)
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
    try {
      const res = await apiFetch<EvalRun & { results: EvalResultRow[] }>(`/api/eval/run?dataset=${dataset}`, {
        method: 'POST',
      })
      setActiveRun(res)
      setResults(res.results)
      await loadRuns()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Evaluation failed.')
    } finally {
      setRunning(false)
    }
  }

  useEffect(() => {
    void loadRuns()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
        <div>
          <h2 className="text-lg font-semibold text-navy-900 flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-brass-500" />
            Live Evaluation Dashboard
          </h2>
          <p className="text-xs text-slate-500">
            Executes the real retrieval + verification pipeline. No hardcoded scores or question-ID shortcuts. CEHPOINT floor: 80% citation accuracy.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={running}
            onClick={() => void triggerRun('dataset_40')}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-navy-900 text-white text-xs font-medium hover:bg-navy-800 disabled:opacity-50"
          >
            {running ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
            Run 40-Q Benchmark
          </button>
          <button
            type="button"
            disabled={running}
            onClick={() => void triggerRun('holdout_unseen')}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-white border border-slate-300 text-navy-900 text-xs font-medium hover:bg-slate-50 disabled:opacity-50"
          >
            Run 10-Q Holdout
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">{error}</div>
      )}

      {activeRun && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {[
              { label: 'Citation Accuracy', val: `${activeRun.citation_accuracy.toFixed(1)}%`, sub: 'Target ≥95% (Min 80%)' },
              { label: 'Retrieval Recall', val: `${activeRun.retrieval_recall.toFixed(1)}%`, sub: `Cit. Recall: ${activeRun.citation_recall.toFixed(1)}%` },
              { label: 'Refusal Accuracy', val: `${activeRun.refusal_accuracy.toFixed(1)}%`, sub: `False Accept: ${activeRun.false_acceptance_rate.toFixed(1)}%` },
              { label: 'Unsupported Rate', val: `${activeRun.unsupported_citation_rate.toFixed(1)}%`, sub: `Avg ${activeRun.avg_latency_ms}ms / p95 ${activeRun.p95_latency_ms}ms` },
            ].map((k) => (
              <div key={k.label} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                <div className="text-[11px] font-medium text-slate-500">{k.label}</div>
                <div className="text-2xl font-bold text-navy-900 mt-1">{k.val}</div>
                <div className="text-[10px] text-slate-400 mt-0.5">{k.sub}</div>
              </div>
            ))}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-3 flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-2">
              {activeRun.passed ? (
                <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 font-semibold">
                  <CheckCircle2 className="w-3.5 h-3.5" /> PASS
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-rose-50 text-rose-800 border border-rose-200 font-semibold">
                  <XCircle className="w-3.5 h-3.5" /> FAIL
                </span>
              )}
              <span className="font-medium text-navy-900">{activeRun.dataset_name}</span>
              <span className="text-slate-500">· Mode: {activeRun.mode_used} · Precision: {activeRun.citation_precision.toFixed(1)}%</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-slate-500">History:</span>
              <select
                value={activeRun.id || activeRun.run_id || ''}
                onChange={(e) => void openRun(e.target.value)}
                className="rounded border border-slate-300 px-2 py-1 text-xs bg-white"
              >
                {runs.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.dataset_name} — {r.citation_accuracy}% ({r.mode_used})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase text-[10px]">
                <tr>
                  <th className="px-3 py-2.5">ID</th>
                  <th className="px-3 py-2.5">Category</th>
                  <th className="px-3 py-2.5">Question</th>
                  <th className="px-3 py-2.5">Expected</th>
                  <th className="px-3 py-2.5">Result</th>
                  <th className="px-3 py-2.5">Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {results.map((row) => (
                  <tr key={row.question_id} className="hover:bg-slate-50">
                    <td className="px-3 py-2 font-mono font-medium text-navy-900">{row.question_id}</td>
                    <td className="px-3 py-2 text-slate-500">{row.category}</td>
                    <td className="px-3 py-2 max-w-xs">{row.question_text}</td>
                    <td className="px-3 py-2 font-mono text-[10px] text-slate-600">
                      {row.expected_refusal ? 'REFUSAL' : row.expected_refs.join(', ')}
                    </td>
                    <td className="px-3 py-2">
                      {row.citation_hit && row.refusal_match ? (
                        <span className="text-emerald-700 font-medium">✓ {row.notes}</span>
                      ) : (
                        <span className="text-rose-700 font-medium">✗ {row.notes}</span>
                      )}
                    </td>
                    <td className="px-3 py-2 font-mono text-slate-500">{row.latency_ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {!activeRun && !running && (
        <div className="bg-white rounded-xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500">
          No evaluation runs recorded yet. Click <strong>Run 40-Q Benchmark</strong> to execute the live pipeline.
        </div>
      )}
    </div>
  )
}
