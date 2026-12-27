import { CalendarClock, CheckCircle2, Clock } from 'lucide-react'

/**
 * Authoritative phased commencement timeline verified verbatim from
 * DPDP Rules, 2025 (G.S.R. 846(E), Rule 1, published 13 November 2025).
 */
export function CommencementTimeline() {
  const phases = [
    {
      date: '13 Nov 2025',
      title: 'Phase I · Immediate',
      rules: 'Rules 1, 2 & 17–21',
      desc: 'Definitions, DPBI constitution, digital office & service rules',
      state: 'active' as const,
    },
    {
      date: '13 Nov 2026',
      title: 'Phase II · +1 Year',
      rules: 'Rule 4',
      desc: 'Registration & obligations of Consent Managers',
      state: 'active' as const,
    },
    {
      date: '13 May 2027',
      title: 'Phase III · +18 Months',
      rules: 'Rules 3, 5–16, 22 & 23',
      desc: 'Notices, security safeguards, breach intimation, child consent & rights',
      state: 'pending' as const,
    },
  ]

  return (
    <div className="bg-white rounded-2xl border border-slate-200/90 card-elevated p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg bg-navy-900 text-brass-200 flex items-center justify-center">
            <CalendarClock className="w-3.5 h-3.5" />
          </div>
          <div>
            <div className="text-xs font-bold text-navy-950 tracking-tight">
              DPDP Rules, 2025 — Phased Commencement Tracker
            </div>
            <div className="text-[10.5px] text-slate-500">
              Verified directly from Official Gazette <span className="font-mono">G.S.R. 846(E)</span> · Rule 1
            </div>
          </div>
        </div>
        <span className="text-[10px] font-semibold px-2.5 py-1 rounded-full bg-navy-900 text-brass-100 tracking-wide">
          Status Reference: Dec 2026
        </span>
      </div>

      <div className="relative grid grid-cols-1 md:grid-cols-3 gap-3">
        {phases.map((p) => (
          <div
            key={p.date}
            className={`relative rounded-xl border p-3.5 transition ${
              p.state === 'active'
                ? 'bg-emerald-50/50 border-emerald-200'
                : 'bg-amber-50/50 border-amber-200 border-dashed'
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-[10px] font-mono font-semibold text-slate-600">{p.date}</span>
              <span
                className={`inline-flex items-center gap-1 text-[9.5px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded-full ${
                  p.state === 'active'
                    ? 'bg-emerald-100 text-emerald-800'
                    : 'bg-amber-100 text-amber-800'
                }`}
              >
                {p.state === 'active' ? (
                  <>
                    <CheckCircle2 className="w-2.5 h-2.5" /> In Force
                  </>
                ) : (
                  <>
                    <Clock className="w-2.5 h-2.5" /> Pending
                  </>
                )}
              </span>
            </div>
            <div className="mt-2 text-xs font-bold text-navy-950">{p.title}</div>
            <div className="text-[11px] font-mono text-navy-700 mt-0.5">{p.rules}</div>
            <p className="text-[11px] text-slate-600 mt-1.5 leading-snug">{p.desc}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
