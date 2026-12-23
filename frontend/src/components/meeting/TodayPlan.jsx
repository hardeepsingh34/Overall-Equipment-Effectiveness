import { useEffect, useState } from 'react'
import { getParts, getPlan } from '../../api/planning.js'
import { listPlcs } from '../../api/plcs.js'
import { count } from '../../utils/format.js'
import { back } from '../../utils/period.js'
import Notice from '../common/Notice.jsx'

/** What each line should make in each shift today. */
export default function TodayPlan() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    Promise.all([getPlan(back(0)), listPlcs(), getParts()]).then(
      ([plan, plcs, parts]) => setData({ plan, plcs, parts }), (e) => setError(e.message))
  }, [])
  const planned = data && data.plan.shifts.some((s) => data.plan.rows.some((r) => r.shift_start === s.start))
  const row = (plc, shift) => data.plan.rows.find((r) => r.plc_id === plc.id && r.shift_start === shift.start)
  return (
    <section className="card">
      <h2>Production plan for today</h2>
      {error && <Notice kind="error">{error}</Notice>}
      {data && !planned && <p className="muted">No targets for today yet. Enter them on the Plan page.</p>}
      {planned && (
        <div className="scroll">
          <table>
            <thead><tr><th>Machine</th>{data.plan.shifts.map((s) => <th key={s.start} className="end">{s.name}</th>)}<th className="end">Whole day</th></tr></thead>
            <tbody>
              {data.plcs.map((plc) => {
                const rows = data.plan.shifts.map((s) => row(plc, s))
                return (
                  <tr key={plc.id}><td>{plc.name}</td>
                    {rows.map((r, i) => (
                      <td key={data.plan.shifts[i].start} className="end">{r ? count(r.quantity) : '–'}
                        {r?.part_id && <small> {data.parts.find((p) => p.id === r.part_id)?.number}</small>}</td>
                    ))}
                    <td className="end"><strong>{rows.some(Boolean) ? count(rows.reduce((sum, r) => sum + (r?.quantity ?? 0), 0)) : '–'}</strong></td></tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
