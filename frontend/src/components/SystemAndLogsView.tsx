import { useEffect, useState } from 'react'
import { Server, Activity, RefreshCw, ShieldAlert, CheckCircle2, Loader2 } from 'lucide-react'
import { apiFetch } from '../api'
import type { LogsResponse, SystemStatus } from '../types'

export function SystemAndLogsView({ tab }: { tab: 'settings' | 'logs' }) {
  const [status, setStatus] = useState<SystemStatus | null>(null)
  const [logs, setLogs] = useState<LogsResponse | null>(null)
  const [rebuilding, setRebuilding] = useState(false)
  const [rebuildMsg, setRebuildMsg] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  async function refresh() {
    setLoadError(null)
    try {
      if (tab === 'settings') {
        setStatus(await apiFetch<SystemStatus>('/api/system/status'))
      } else {
        setLogs(await apiFetch<LogsResponse>('/api/system/logs'))
      }
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : 'Unable to load system data.')
    }
  }

  useEffect(() => {
    void refresh()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab])

  async function rebuildIndex() {
    setRebuilding(true)
    setRebuildMsg(null)
    try {
      const res = await apiFetch<{ indexed_chunks: number; model: string }>('/api/system/embeddings/rebuild', {
        method: 'POST',
      })
      setRebuildMsg(`Rebuilt ONNX index (${res.model}): ${res.indexed_chunks} chunks.`)
      await refresh()
    } catch (err) {
      setRebuildMsg(err instanceof Error ? err.message : 'Rebuild failed.')
    } finally {
      setRebuilding(false)
    }
  }

  if (tab === 'settings') {
    return (
      <div className="p-6 max-w-4xl mx-auto space-y-5">
        <div className="border-b border-slate-200 pb-3">
          <h2 className="text-lg font-semibold text-navy-900 flex items-center gap-2">
            <Server className="w-5 h-5 text-brass-500" />
            Model Settings &amp; System Status
          </h2>
          <p className="text-xs text-slate-500">Secrets are managed exclusively via environment variables (.env) and never exposed in the UI.</p>
        </div>

        {loadError && (
          <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">{loadError}</div>
        )}
        {status && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
              <div className="text-xs font-semibold uppercase text-slate-500">Database &amp; FTS5</div>
              <div className="flex items-center gap-2 text-sm font-medium text-navy-900">
                <CheckCircle2 className={`w-4 h-4 ${status.database.ok ? 'text-emerald-600' : 'text-rose-600'}`} />
                {status.database.detail}
              </div>
              <div className="text-xs text-slate-500">Environment: {status.environment}</div>
            </div>

            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
              <div className="text-xs font-semibold uppercase text-slate-500">Local ONNX Embeddings</div>
              <div className="text-sm font-medium text-navy-900">{status.embeddings.model}</div>
              <div className="text-xs text-slate-600">
                Enabled: {String(status.embeddings.enabled)} · Indexed chunks: {status.embeddings.indexed_chunks}
              </div>
              <button
                type="button"
                disabled={rebuilding}
                onClick={() => void rebuildIndex()}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-navy-900 text-white text-xs font-medium disabled:opacity-50"
              >
                {rebuilding ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
                Rebuild Vector Index
              </button>
              {rebuildMsg && <div className="text-[11px] text-emerald-700">{rebuildMsg}</div>}
            </div>

            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2 md:col-span-2">
              <div className="text-xs font-semibold uppercase text-slate-500">LLM Provider &amp; Privacy Disclosure</div>
              <div className="text-sm font-semibold text-navy-900">
                Configured: <code className="bg-slate-100 px-1.5 py-0.5 rounded">{status.llm.configured_provider}</code>
                {status.llm.active_model ? ` (${status.llm.active_model})` : ''}
              </div>
              <div className="text-xs text-slate-600">{status.llm.detail}</div>
              <div
                className={`p-3 rounded-lg border text-xs flex items-start gap-2 ${
                  status.llm.external_provider
                    ? 'bg-amber-50 border-amber-200 text-amber-900'
                    : 'bg-emerald-50 border-emerald-200 text-emerald-900'
                }`}
              >
                <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{status.llm.disclosure}</span>
              </div>
              <div className="text-[11px] text-slate-500 pt-1">
                Bounded agent limits: max {status.agent_limits.max_iterations} steps · {status.agent_limits.timeout_seconds}s timeout ·
                top_k={status.agent_limits.retrieval_top_k} · RRF k={status.agent_limits.rrf_k}
              </div>
            </div>
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-5">
      <div className="flex items-center justify-between border-b border-slate-200 pb-3">
        <div>
          <h2 className="text-lg font-semibold text-navy-900 flex items-center gap-2">
            <Activity className="w-5 h-5 text-brass-500" />
            Usage, Latency &amp; Tool Execution Logs
          </h2>
          <p className="text-xs text-slate-500">Privacy-conscious operational logs (no secrets, passwords, or private legal text).</p>
        </div>
        <button type="button" onClick={() => void refresh()} className="px-3 py-1.5 rounded border border-slate-300 text-xs bg-white hover:bg-slate-50">
          Refresh
        </button>
      </div>

      {loadError && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">{loadError}</div>
      )}
      {logs && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <div className="text-[11px] text-slate-500">Total Requests</div>
              <div className="text-2xl font-bold text-navy-900">{logs.summary.total_requests}</div>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <div className="text-[11px] text-slate-500">Avg Latency</div>
              <div className="text-2xl font-bold text-navy-900">{logs.summary.avg_latency_ms} ms</div>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <div className="text-[11px] text-slate-500">Refused Queries</div>
              <div className="text-2xl font-bold text-navy-900">{logs.summary.refused_count}</div>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <div className="text-[11px] text-slate-500">Tokens (In / Out)</div>
              <div className="text-lg font-bold text-navy-900 mt-1">
                {logs.summary.total_tokens_in} / {logs.summary.total_tokens_out}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
              <div className="px-4 py-2.5 border-b border-slate-200 text-xs font-semibold text-navy-900">Recent Audit Logs</div>
              <table className="w-full text-[11px] text-left">
                <thead className="bg-slate-50 text-slate-500 uppercase text-[10px]">
                  <tr><th className="px-3 py-2">Request</th><th className="px-3 py-2">Status</th><th className="px-3 py-2">Mode</th><th className="px-3 py-2">Latency</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {logs.audit_logs.map((a) => (
                    <tr key={a.id}>
                      <td className="px-3 py-1.5 font-mono text-slate-600">{a.request_id}</td>
                      <td className="px-3 py-1.5 font-medium">{a.status}</td>
                      <td className="px-3 py-1.5 text-slate-500">{a.provider || '—'}</td>
                      <td className="px-3 py-1.5 font-mono">{a.latency_ms ?? 0} ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
              <div className="px-4 py-2.5 border-b border-slate-200 text-xs font-semibold text-navy-900">Bounded Tool Call Traces</div>
              <table className="w-full text-[11px] text-left">
                <thead className="bg-slate-50 text-slate-500 uppercase text-[10px]">
                  <tr><th className="px-3 py-2">Tool</th><th className="px-3 py-2">Summary</th><th className="px-3 py-2">Time</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {logs.tool_logs.map((t) => (
                    <tr key={t.id}>
                      <td className="px-3 py-1.5 font-mono text-navy-900">{t.tool_name}</td>
                      <td className="px-3 py-1.5 text-slate-600 max-w-[220px] truncate" title={t.result_summary}>{t.result_summary}</td>
                      <td className="px-3 py-1.5 font-mono">{t.duration_ms} ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
