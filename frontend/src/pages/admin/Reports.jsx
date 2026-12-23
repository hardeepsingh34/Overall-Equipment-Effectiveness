import { useEffect, useState } from 'react'
import { listPlcs } from '../../api/plcs.js'
import { excelUrl, getReport } from '../../api/reports.js'
import Field from '../../components/common/Field.jsx'
import Notice from '../../components/common/Notice.jsx'
import OeeTrend from '../../components/report/OeeTrend.jsx'
import ReasonBars from '../../components/report/ReasonBars.jsx'
import TotalsTable from '../../components/report/TotalsTable.jsx'
import { count, day, duration, percent } from '../../utils/format.js'

const iso = (date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
const back = (days) => { const d = new Date(); d.setDate(d.getDate() - days); return iso(d) }
const PERIODS = [['7 days', 6], ['30 days', 29], ['90 days', 89]]

export default function Reports() {
  const [filter, setFilter] = useState(() => ({ first: back(6), last: back(0), machine: '' }))
  const [plcs, setPlcs] = useState([])
  const [state, setState] = useState({ report: null, error: '' })
  const { report, error } = state
  useEffect(() => { listPlcs().then(setPlcs, () => {}) }, [])
  useEffect(() => {
    let current = true // a slow answer must not replace a newer one
    if (!filter.first || !filter.last) return undefined
    getReport(filter).then(
      (next) => { if (current) setState({ report: next, error: '' }) },
      (e) => { if (current) setState({ report: null, error: e.message }) })
    return () => { current = false }
  }, [filter])
  const change = (part) => setFilter((now) => ({ ...now, ...part }))
  const t = report?.totals
  const many = report?.machines.length > 1

  return (
    <>
      <div className="row spread wide">
        <h1>Reports</h1>
        {report?.shifts.length > 0 && <a className="button" href={excelUrl(filter)}>Download Excel</a>}
      </div>
      <div className="row">
        <Field label="From" type="date" value={filter.first} max={filter.last} onChange={(e) => change({ first: e.target.value })} />
        <Field label="To" type="date" value={filter.last} min={filter.first} onChange={(e) => change({ last: e.target.value })} />
        <Field label="Machine">
          <select value={filter.machine} onChange={(e) => change({ machine: e.target.value })}>
            <option value="">All machines</option>
            {plcs.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </Field>
        {PERIODS.map(([label, days]) => (
          <button key={label} aria-pressed={filter.last === back(0) && filter.first === back(days)}
            onClick={() => change({ first: back(days), last: back(0) })}>{label}</button>
        ))}
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      {report && !report.shifts.length && <Notice>No finished shifts in this period. A shift appears here a few minutes after it ends.</Notice>}
      {report?.shifts.length > 0 && (
        <>
          <section className="card">
            <dl className="figures totals">
              {[['OEE', percent(t.oee)], ['Availability', percent(t.availability)], ['Performance', percent(t.performance)],
                ['Quality', percent(t.quality)], ['Parts made', count(t.total)], ['Rejected', count(t.rejected)],
                ...(t.target ? [['Target reached', percent(t.attainment)]] : []),
                ...(t.stopped_sec ? [['Stopped, no reason', duration(t.stopped_sec)]] : []),
                ['Breakdown time', duration(t.breakdown_sec)], ['No data', duration(t.no_data_sec)]].map(([name, value]) => (
                <div key={name}><dt>{name}</dt><dd>{value}</dd></div>
              ))}
            </dl>
          </section>
          <section className="card">
            <h2>OEE by day</h2>
            <OeeTrend days={report.days} />
            <details><summary>Table of days</summary><TotalsTable keys={[['Day', (r) => day(r.date)]]} rows={report.days} /></details>
          </section>
          {many && <section className="card"><h2>Machines</h2><TotalsTable keys={[['Machine', (r) => r.machine]]} rows={report.machines} /></section>}
          <div className="cards">
            <section className="card"><h2>Breakdown reasons</h2>
              <ReasonBars show={duration} rows={report.breakdown_reasons.map((r) => ({ reason: r.reason, amount: r.seconds, count: r.count }))} /></section>
            <section className="card"><h2>Reject reasons</h2>
              <ReasonBars show={count} rows={report.reject_reasons.map((r) => ({ reason: r.reason, amount: r.quantity }))} /></section>
          </div>
          <section className="card">
            <h2>Shifts</h2>
            <TotalsTable keys={[['Day', (r) => day(r.date)], ['Shift', (r) => r.shift], ['Machine', (r) => r.machine]]} rows={[...report.shifts].reverse()} />
          </section>
        </>
      )}
    </>
  )
}
