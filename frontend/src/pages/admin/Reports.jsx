import { useEffect, useState } from 'react'
import { listPlcs } from '../../api/plcs.js'
import { excelUrl, pdfUrl } from '../../api/reports.js'
import Field from '../../components/common/Field.jsx'
import Notice from '../../components/common/Notice.jsx'
import CallsTable from '../../components/report/CallsTable.jsx'
import DayTrend from '../../components/report/DayTrend.jsx'
import HoursTable from '../../components/report/HoursTable.jsx'
import LossPareto from '../../components/report/LossPareto.jsx'
import Pareto from '../../components/report/Pareto.jsx'
import { periodsOf, UnitChoice } from '../../components/report/Period.jsx'
import TargetBars from '../../components/report/TargetBars.jsx'
import TotalsTable from '../../components/report/TotalsTable.jsx'
import Waterfall from '../../components/report/Waterfall.jsx'
import { useReport } from '../../hooks/useReport.js'
import { count, day, duration, percent } from '../../utils/format.js'
import { back, UNITS } from '../../utils/period.js'

const PERIODS = [['Yesterday', 1, 1], ['7 days', 6, 0], ['30 days', 29, 0], ['90 days', 89, 0], ['1 year', 364, 0]]

export default function Reports() {
  const [filter, setFilter] = useState(() => ({ first: back(6), last: back(0), machine: '' }))
  const [plcs, setPlcs] = useState([])
  const [unit, setUnit] = useState('day')
  const { report, error } = useReport(filter)
  useEffect(() => { listPlcs().then(setPlcs, () => {}) }, [])
  const change = (part) => setFilter((now) => ({ ...now, ...part }))
  const t = report?.totals
  const many = report?.machines.length > 1
  const by = report && periodsOf(report, unit).length > 1 ? unit : 'day' // a short period has no weeks or months to compare
  const periods = report ? periodsOf(report, by) : []
  const name = UNITS[by].label.toLowerCase()

  return (
    <>
      <div className="row spread wide">
        <h1>Reports</h1>
        {report?.shifts.length > 0 && (
          <div className="row"><a className="button" href={pdfUrl(filter)}>Download PDF</a><a className="button" href={excelUrl(filter)}>Download Excel</a></div>
        )}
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
        {PERIODS.map(([label, from, to]) => (
          <button key={label} aria-pressed={filter.last === back(to) && filter.first === back(from)}
            onClick={() => change({ first: back(from), last: back(to) })}>{label}</button>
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
                ...(t.stopped_sec ? [['Stopped time', duration(t.stopped_sec)]] : []),
                ['Breakdown time', duration(t.breakdown_sec)], ['No data', duration(t.no_data_sec)]].map(([name, value]) => (
                <div key={name}><dt>{name}</dt><dd>{value}</dd></div>
              ))}
            </dl>
          </section>
          <UnitChoice report={report} value={by} onChange={setUnit} />
          <section className="card">
            <h2>OEE by {name}</h2>
            <DayTrend days={periods} unit={by} full label="OEE" value={(d) => d.oee} note={(d) => [
              `Availability ${percent(d.availability)}`, `Performance ${percent(d.performance)}`, `Quality ${percent(d.quality)}`]} />
            <details><summary>Table by {name}</summary><TotalsTable keys={[[UNITS[by].label, (r) => UNITS[by].long(r.date)]]} rows={periods} /></details>
          </section>
          <section className="card"><h2>Target and actual by {name}</h2><TargetBars periods={periods} unit={by} /></section>
          {report.hours.length > 0 && <section className="card"><h2>Hours</h2><HoursTable hours={report.hours} /></section>}
          {many && <section className="card"><h2>Machines</h2><TotalsTable keys={[['Machine', (r) => r.machine]]} rows={report.machines} /></section>}
          {report.waterfall.length > 0 && (
            <section className="card">
              <h2>From planned time to good parts</h2>
              <p className="muted">Each step shows the time lost. The last bar as a share of planned time is the OEE.</p>
              <Waterfall steps={report.waterfall} />
              {t.performance == null && <p className="muted">Slow running and rejects need an ideal cycle time for every shift.</p>}
            </section>
          )}
          <LossPareto losses={report.losses} />
          <section className="card">
            <h2>Scrap by {name}</h2>
            <DayTrend days={periods} unit={by} label="scrap" value={(d) => (d.total ? d.rejected / d.total : null)}
              note={(d) => [`${count(d.rejected)} of ${count(d.total)} parts rejected`]} />
            <h3>Reject reasons</h3>
            <Pareto heading="Reason" show={count} rows={report.reject_reasons.map((r) => ({ name: r.reason, amount: r.quantity }))} />
          </section>
          {report.calls.length > 0 && (
            <section className="card"><h2>Calls for help</h2><CallsTable calls={report.calls} /></section>
          )}
          <section className="card">
            <h2>Shifts</h2>
            <TotalsTable keys={[['Day', (r) => day(r.date)], ['Shift', (r) => r.shift], ['Machine', (r) => r.machine]]} rows={[...report.shifts].reverse()} />
          </section>
        </>
      )}
    </>
  )
}
