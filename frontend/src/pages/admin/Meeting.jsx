import { useRef, useState } from 'react'
import Field from '../../components/common/Field.jsx'
import Notice from '../../components/common/Notice.jsx'
import LineCards from '../../components/meeting/LineCards.jsx'
import TodayPlan from '../../components/meeting/TodayPlan.jsx'
import DayTrend from '../../components/report/DayTrend.jsx'
import LossPareto from '../../components/report/LossPareto.jsx'
import { Choice, periodsOf } from '../../components/report/Period.jsx'
import TargetBars from '../../components/report/TargetBars.jsx'
import TotalsTable from '../../components/report/TotalsTable.jsx'
import Waterfall from '../../components/report/Waterfall.jsx'
import { useReport } from '../../hooks/useReport.js'
import { count, day, percent } from '../../utils/format.js'
import { back, monthName, monthOf, plus } from '../../utils/period.js'

const scrap = (t) => (t.total ? t.rejected / t.total : null)

function Trends({ report, unit, title }) {
  const periods = periodsOf(report, unit)
  return (
    <div className="two">
      <section className="card">
        <h2>OEE, {title}</h2>
        <DayTrend days={periods} unit={unit} full label="OEE" value={(p) => p.oee} note={(p) => [
          `Availability ${percent(p.availability)}`, `Performance ${percent(p.performance)}`, `Quality ${percent(p.quality)}`]} />
      </section>
      <section className="card"><h2>Target and actual, {title}</h2><TargetBars periods={periods} unit={unit} /></section>
      <section className="card">
        <h2>Scrap, {title}</h2>
        <DayTrend days={periods} unit={unit} label="scrap" value={scrap} note={(p) => [`${count(p.rejected)} of ${count(p.total)} parts rejected`]} />
      </section>
    </div>
  )
}

function Daily() {
  const [picked, setPicked] = useState('')
  const end = picked || back(1)
  const trend = useReport({ first: plus(end, -13), last: end })
  // Without a choice, the last day with production is shown, so Monday's meeting sees Saturday.
  const chosen = picked || trend.report?.days.at(-1)?.date
  const { report, error } = useReport(chosen && { first: chosen, last: chosen })
  const problem = trend.error || error
  return (
    <>
      <Field label="Day" type="date" required={false} value={chosen ?? end} max={back(0)} onChange={(e) => setPicked(e.target.value)} />
      {problem && <Notice kind="error">{problem}</Notice>}
      {trend.report && !trend.report.days.length && <Notice>No finished shifts in these two weeks.</Notice>}
      {trend.report?.days.length > 0 && report && (
        <>
          <h2>{day(report.first)}</h2>
          {report.shifts.length ? <LineCards report={report} /> : <Notice>No finished shifts on this day.</Notice>}
          <TodayPlan />
          <Trends report={trend.report} unit="day" title="last 14 days" />
          {report.shifts.length > 0 && <LossPareto losses={report.losses} />}
        </>
      )}
    </>
  )
}

function Monthly() {
  const [month, setMonth] = useState(back(0).slice(0, 7))
  const range = monthOf(month)
  const year = useReport({ first: monthOf(month, 11).first, last: range.last })
  const { report, error } = useReport(range)
  const problem = year.error || error
  return (
    <>
      <Field label="Month" type="month" value={month} max={back(0).slice(0, 7)} onChange={(e) => { if (e.target.value) setMonth(e.target.value) }} />
      {problem && <Notice kind="error">{problem}</Notice>}
      {year.report && !year.report.months.length && <Notice>No finished shifts in these 12 months.</Notice>}
      {year.report?.months.length > 0 && report && (
        <>
          <h2>{monthName(range.first)}</h2>
          {report.shifts.length > 0 ? <LineCards report={report} /> : <Notice>No finished shifts in this month.</Notice>}
          <Trends report={year.report} unit="month" title="last 12 months" />
          {report.shifts.length > 0 && (
            <>
              <div className="two">
                <LossPareto losses={report.losses} />
                <section className="card"><h2>From planned time to good parts</h2><Waterfall steps={report.waterfall} /></section>
              </div>
              <section className="card"><h2>Weeks in this month</h2><TotalsTable keys={[['Week from', (r) => day(r.date)]]} rows={report.weeks} /></section>
            </>
          )}
        </>
      )}
    </>
  )
}

/** For review meetings: Tier 3 looks at yesterday, Tier 4 at the month. */
export default function Meeting() {
  const page = useRef(null)
  const [tier, setTier] = useState('3')
  return (
    <div className="meeting" ref={page}>
      <div className="row spread wide">
        <h1>Meeting</h1>
        <div className="row">
          <Choice label="Meeting" options={[['3', 'Tier 3: daily'], ['4', 'Tier 4: monthly']]} value={tier} onChange={setTier} />
          <button onClick={() => (document.fullscreenElement ? document.exitFullscreen() : page.current.requestFullscreen()).catch(() => {})}>Full screen</button>
        </div>
      </div>
      {tier === '3' ? <Daily /> : <Monthly />}
    </div>
  )
}
