import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip,
  XAxis, YAxis } from 'recharts'
import { day, pct } from './api.js'

const short = { day: 'numeric', month: 'short' }

function TrendTooltip({ active, payload, label, target }) {
  if (!active || !payload?.length) return null
  return (
    <div className="tooltip">
      <strong>{day(label)}</strong>
      {payload.map((p) => (
        <div key={p.dataKey}><i style={{ background: p.color }} />{p.name} {pct(p.value)}</div>
      ))}
      {target != null && <div>Target {pct(target, 0)}</div>}
    </div>
  )
}

/** Daily percentages. series: [{ key, name, color }] */
export function Trend({ daily, series, target }) {
  const rows = daily.map((d) => ({ ...d, t: Date.parse(d.date) }))
  const values = rows.flatMap((r) => series.map((s) => r[s.key])).filter((v) => v != null)
  if (target != null) values.push(target)
  // Round the axis out to whole 5% steps, always at least 10% tall.
  const low = Math.max(0, Math.floor(Math.min(...values) * 20 - 0.2))
  const high = Math.max(low + 2, Math.ceil(Math.max(...values) * 20 - 0.001))
  const step = Math.ceil((high - low) / 6)
  const yTicks = []
  for (let i = low; i < high + step; i += step) yTicks.push(i / 20)
  const every = Math.ceil(rows.length / 6)
  const xTicks = rows.filter((_, i) => i % every === 0).map((r) => r.t)

  return (
    <>
    {series.length > 1 && (
      <div className="legend">
        {series.map((s) => <span key={s.key}><i style={{ background: s.color }} />{s.name}</span>)}
      </div>
    )}
    <ResponsiveContainer width="100%" height={series.length > 1 ? 256 : 280}>
      <LineChart data={rows} margin={{ top: 20, right: 20, bottom: 0, left: 0 }} accessibilityLayer>
        <CartesianGrid vertical={false} stroke="var(--grid)" />
        <XAxis dataKey="t" type="number" scale="time" domain={['dataMin', 'dataMax']}
          ticks={xTicks} tickFormatter={(t) => day(t, short)} stroke="var(--axis)"
          tick={{ fill: 'var(--muted)', fontSize: 12 }} tickLine={false}
          padding={{ left: 12, right: 12 }} />
        <YAxis domain={[yTicks[0], yTicks.at(-1)]} ticks={yTicks} tickFormatter={(v) => pct(v, 0)}
          stroke="var(--axis)" tick={{ fill: 'var(--muted)', fontSize: 12 }}
          tickLine={false} axisLine={false} width={48} />
        <Tooltip content={<TrendTooltip target={target} />} cursor={{ stroke: 'var(--axis)' }} />
        {target != null && (
          <ReferenceLine y={target} stroke="var(--muted)" strokeWidth={1.5} strokeDasharray="6 4"
            label={{ value: `Target ${pct(target, 0)}`, position: 'insideBottomLeft',
              fill: 'var(--muted)', fontSize: 12 }} />
        )}
        {series.map((s) => (
          <Line key={s.key} dataKey={s.key} name={s.name} stroke={s.color} strokeWidth={2}
            dot={rows.length > 45 ? false : { r: 4, fill: s.color, stroke: 'var(--surface)', strokeWidth: 2 }}
            activeDot={{ r: 5, stroke: 'var(--surface)', strokeWidth: 2 }} isAnimationActive={false} />
        ))}
      </LineChart>
    </ResponsiveContainer>
    </>
  )
}

/** Horizontal bars. rows: [{ name, value, label, details: [text] }] */
export function Bars({ rows, max, target }) {
  return (
    <div className="bars">
      {target != null && (
        <div className="bar-row target-label" aria-hidden="true">
          <span /><span className="track"><b style={{ left: `${(target / max) * 100}%` }}>Target {pct(target, 0)}</b></span><span />
        </div>
      )}
      {rows.map((r) => (
        <div className="bar-row" key={r.name} tabIndex={0}
          aria-label={`${r.name}: ${r.label}. ${r.details.join(', ')}`}>
          <span className="bar-name">{r.name}</span>
          <span className="track">
            <i style={{ width: `${((r.value ?? 0) / max) * 100}%` }} />
            {target != null && <em style={{ left: `${(target / max) * 100}%` }} />}
          </span>
          <span className="bar-value">{r.label}</span>
          <div className="tooltip hover" aria-hidden="true">
            <strong>{r.name}</strong>
            {r.details.map((d) => <div key={d}>{d}</div>)}
          </div>
        </div>
      ))}
    </div>
  )
}

/** OEE for each machine and shift. A real table, so it needs no table view. */
export function ShiftHeatmap({ cells, shifts }) {
  const machines = [...new Set(cells.map((c) => c.machine))]
  const value = Object.fromEntries(cells.map((c) => [`${c.machine}|${c.shift}`, c.oee]))
  const known = cells.map((c) => c.oee).filter((v) => v != null)
  const low = Math.min(...known)
  const range = Math.max(...known) - low
  const step = (v) => (range ? Math.min(5, Math.floor(((v - low) / range) * 6)) : 3)
  return (
    <table className="heatmap">
      <thead><tr><th scope="col">Machine</th>{shifts.map((s) => <th scope="col" key={s}>{s}</th>)}</tr></thead>
      <tbody>
        {machines.map((m) => (
          <tr key={m}>
            <th scope="row">{m}</th>
            {shifts.map((s) => {
              const v = value[`${m}|${s}`]
              return <td key={s} className={v == null ? '' : `seq-${step(v)}`}>{v == null ? '–' : pct(v)}</td>
            })}
          </tr>
        ))}
      </tbody>
    </table>
  )
}
