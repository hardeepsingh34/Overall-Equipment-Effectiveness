import { useEffect, useState } from 'react'
import { api, day, filterQuery, pct } from './api.js'
import { Bars, ShiftHeatmap, Trend } from './charts.jsx'

const FACTORS = [
  { key: 'availability', name: 'Availability', color: 'var(--series-1)' },
  { key: 'performance', name: 'Performance', color: 'var(--series-2)' },
  { key: 'quality', name: 'Quality', color: 'var(--series-3)' },
]
const OEE = [{ key: 'oee', name: 'OEE', color: 'var(--series-1)' }]

function Picker({ label, all, options, chosen, onChange }) {
  const toggle = (o) =>
    onChange(chosen.includes(o) ? chosen.filter((c) => c !== o) : [...chosen, o])
  const close = (e) => {
    if (!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.open = false
  }
  return (
    <div className="field">
      <span>{label}</span>
      <details className="picker" onBlur={close}
        onKeyDown={(e) => { if (e.key === 'Escape') e.currentTarget.open = false }}>
        <summary aria-label={`${label}: ${chosen.join(', ') || all}`}>{chosen.join(', ') || all}</summary>
        <div className="menu" tabIndex={-1}>
          {options.map((o) => (
            <label key={o}>
              <input type="checkbox" checked={chosen.includes(o)} onChange={() => toggle(o)} />{o}
            </label>
          ))}
          {chosen.length > 0 && <button onClick={() => onChange([])}>Clear</button>}
        </div>
      </details>
    </div>
  )
}

function Kpi({ name, value, change }) {
  const points = change == null ? null : Math.round(change * 1000) / 10
  const tone = points > 0 ? 'up' : points < 0 ? 'down' : ''
  return (
    <div className="card kpi">
      <span>{name}</span>
      <strong>{pct(value)}</strong>
      {points != null && (
        <small className={tone}>
          {points === 0 ? 'No change' : `${points > 0 ? '▲ +' : '▼ −'}${Math.abs(points).toFixed(1)} pts`}
        </small>
      )}
    </div>
  )
}

function Chart({ title, children, columns, rows }) {
  return (
    <section className="card">
      <h2>{title}</h2>
      {children}
      {rows && (
        <details className="table-view">
          <summary>View as table</summary>
          <div className="scroll">
            <table>
              <thead><tr>{columns.map(([, name]) => <th scope="col" key={name}>{name}</th>)}</tr></thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i}>{columns.map(([key, name, format]) => (
                    <td key={name}>{format ? format(r[key]) : r[key]}</td>))}</tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </section>
  )
}

const count = (v) => v.toLocaleString('en-GB')
const hours = (v) => `${v.toLocaleString('en-GB', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} h`
const factorColumns = FACTORS.map((f) => [f.key, f.name, (v) => pct(v)])

export default function Dashboard({ options, filters, setFilters }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const set = (changes) => setFilters((f) => ({ ...f, ...changes }))

  const ready = filters.period !== 'custom' || (filters.start && filters.end)
  const query = ready ? filterQuery(filters) : null
  useEffect(() => {
    if (query == null) return undefined
    const abort = new AbortController()
    setLoading(true)
    api(`dashboard?${query}`, { signal: abort.signal }).then(
      (d) => { setData(d); setError(''); setLoading(false) },
      (e) => { if (e.name !== 'AbortError') { setError(e.message); setLoading(false) } })
    return () => abort.abort()
  }, [query])

  if (!options.last) {
    return <p className="note">There are no records yet. <a href="#/enter">Enter your first shift</a>.</p>
  }

  const target = Math.min(100, Math.max(1, Number(filters.target) || 85)) / 100
  const changePeriod = (period) => set(period === 'custom' && !filters.start
    ? { period, start: data?.start ?? options.first, end: data?.end ?? options.last } : { period })

  return (
    <>
      {options.sample_count > 0 && (
        <p className="note warn">
          This includes made-up sample data. You can remove it on the <a href="#/enter">Enter data</a> page.
        </p>
      )}
      <div className="filters">
        <label className="field"><span>Period</span>
          <select value={filters.period} onChange={(e) => changePeriod(e.target.value)}>
            <option value="7">Last 7 days</option>
            <option value="30">Last 30 days</option>
            <option value="90">Last 90 days</option>
            <option value="custom">Custom dates</option>
          </select>
        </label>
        {filters.period === 'custom' && ['start', 'end'].map((k) => (
          <label className="field" key={k}><span>{k === 'start' ? 'From' : 'To'}</span>
            <input type="date" value={filters[k]} min={options.first} max={options.last}
              onChange={(e) => set({ [k]: e.target.value })} />
          </label>
        ))}
        <Picker label="Machines" all="All machines" options={options.machines}
          chosen={filters.machines} onChange={(machines) => set({ machines })} />
        <Picker label="Shifts" all="All shifts" options={options.shifts}
          chosen={filters.shifts} onChange={(shifts) => set({ shifts })} />
        <label className="field narrow"><span>OEE target %</span>
          <input type="number" min="1" max="100" value={filters.target}
            onChange={(e) => set({ target: e.target.value })} />
        </label>
        {query != null && <a className="button" href={`/api/records.csv?${query}`} download>Download CSV</a>}
      </div>

      {error && <p className="note error" role="alert">{error}</p>}
      {!error && data?.empty && <p className="note">No records match these filters.</p>}
      {!error && data && !data.empty && (
        <div className={loading ? 'results loading' : 'results'} aria-busy={loading}>
          <p className="muted">
            {day(data.start)} to {day(data.end)}
            {data.change && `, compared with the previous ${data.days} days`}
          </p>
          <div className="kpis">
            {[...OEE, ...FACTORS].map(({ key, name }) => (
              <Kpi key={key} name={name} value={data.kpis[key]} change={data.change?.[key]} />
            ))}
          </div>
          {data.biggest_loss && (
            <p><strong>Biggest loss: {data.biggest_loss.name.toLowerCase()}</strong>,{' '}
              {count(Math.round(data.biggest_loss.hours))} hours, or{' '}
              {pct(data.biggest_loss.share, 0)} of planned time.</p>
          )}
          {data.kpis.performance > 1 && (
            <p className="note warn">Performance is above 100%. An ideal cycle time is probably set too high.</p>
          )}
          <div className="grid">
            <Chart title="OEE by day" rows={data.daily} columns={[['date', 'Date', (v) => day(v)], ['oee', 'OEE', (v) => pct(v)]]}>
              <Trend daily={data.daily} series={OEE} target={target} />
            </Chart>
            <Chart title="OEE factors by day" rows={data.daily} columns={[['date', 'Date', (v) => day(v)], ...factorColumns]}>
              <Trend daily={data.daily} series={FACTORS} />
            </Chart>
            <Chart title="OEE by machine" rows={data.machines}
              columns={[['machine', 'Machine'], ['oee', 'OEE', (v) => pct(v)], ...factorColumns,
                ['total_count', 'Total parts', count], ['good_count', 'Good parts', count]]}>
              <Bars target={target} max={Math.max(1, ...data.machines.map((m) => m.oee ?? 0))}
                rows={data.machines.map((m) => ({
                  name: m.machine, value: m.oee, label: pct(m.oee),
                  details: FACTORS.map((f) => `${f.name} ${pct(m[f.key])}`),
                }))} />
            </Chart>
            <Chart title="Downtime by reason" rows={data.reasons.length ? data.reasons : null}
              columns={[['reason', 'Reason'], ['hours', 'Hours', hours], ['share', 'Share', pct], ['cumulative', 'Cumulative', pct]]}>
              {data.reasons.length ? (
                <Bars max={data.reasons[0].hours} rows={data.reasons.map((r) => ({
                  name: r.reason, value: r.hours, label: hours(r.hours),
                  details: [`${pct(r.share, 0)} of downtime`, `${pct(r.cumulative, 0)} cumulative`],
                }))} />
              ) : <p className="muted">No downtime was recorded in this period.</p>}
            </Chart>
          </div>
          <Chart title="OEE by machine and shift">
            <ShiftHeatmap cells={data.by_shift} shifts={data.shifts} />
          </Chart>
        </div>
      )}
    </>
  )
}
