import { count, duration, percent } from '../../utils/format.js'
import { STATES } from '../../utils/states.js'

function Reasons({ title, items, format }) {
  if (!items.length) return null
  return (
    <div>
      <h3>{title}</h3>
      <ul className="plain">
        {items.slice(0, 5).map((r) => <li key={r.reason}><span>{r.reason}</span><span>{format(r.amount)}</span></li>)}
      </ul>
    </div>
  )
}

export default function MachineCard({ machine: m, now }) {
  const state = STATES[m.state]
  const times = [['Running', m.run_sec], ['Idle', m.idle_sec], ['Stopped', m.stopped_sec], ['Breakdown', m.breakdown_sec],
    ['Shutdown', m.shutdown_sec], ['No data', m.no_data_sec]].filter(([, s]) => s >= 1)
  return (
    <section className="card">
      <div className="row spread">
        <h2>{m.name}</h2>
        <span className={`state ${m.state}`}><span aria-hidden="true">{state.icon}</span> {state.label}</span>
      </div>
      <p className="muted">
        {m.reason && `${m.reason}. `}
        {m.since && (m.state === 'no_data' ? 'Last read ' : 'For ')}
        {m.since && duration((Date.parse(now) - Date.parse(m.since)) / 1000)}
        {m.since && m.state === 'no_data' && ' ago'}
      </p>
      {(m.part || m.target != null) && (
        <p>{m.part && `Running part: ${m.part}. `}{m.target != null && `Target: ${count(m.target)} good parts, ${count(Math.abs(m.ahead))} ${m.ahead < 0 ? 'behind' : 'ahead'} now.`}</p>
      )}
      {m.calls?.length > 0 && <p className="bad">Needs attention: {m.calls.map((c) => c.text + (c.answered_by ? ` (${c.answered_by} is coming)` : '')).join(', ')}</p>}
      {m.error && <p className="bad">{m.error}</p>}
      <dl className="figures">
        <div className="main"><dt>OEE</dt><dd>{percent(m.oee)}</dd></div>
        <div><dt>Availability</dt><dd>{percent(m.availability)}</dd></div>
        <div><dt>Performance</dt><dd>{percent(m.performance)}</dd></div>
        <div><dt>Quality</dt><dd>{percent(m.quality)}</dd></div>
        <div><dt>Total</dt><dd>{count(m.total)}</dd></div>
        <div><dt>Good</dt><dd>{count(m.good)}</dd></div>
        <div><dt>Rejected</dt><dd>{count(m.rejected)}</dd></div>
      </dl>
      {m.performance > 1.05 && <p className="bad">Performance is above 100%. The ideal cycle time is probably too long.</p>}
      {m.total > 0 && m.performance == null && m.run_sec > 0 && <p className="bad">OEE needs an ideal cycle time. Set it on the PLC page, or choose the running part.</p>}
      <div className="two">
        <Reasons title="Time this shift" items={times.map(([reason, amount]) => ({ reason, amount }))} format={duration} />
        <Reasons title="Losses" items={m.loss_reasons} format={duration} />
        <Reasons title="Rejects" items={m.reject_reasons} format={count} />
      </div>
    </section>
  )
}
