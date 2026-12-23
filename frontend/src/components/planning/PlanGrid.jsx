import { useEffect, useState } from 'react'
import { getLastPlan, getPlan, savePlan } from '../../api/planning.js'
import { useAction } from '../../hooks/useAction.js'
import { count, day as dayText } from '../../utils/format.js'
import Notice from '../common/Notice.jsx'

const key = (line, start) => `${line}|${start}`
const toCells = (rows) => Object.fromEntries(rows.map((r) => [key(r.plc_id, r.shift_start),
  { quantity: String(r.quantity), part: r.part_id == null ? '' : String(r.part_id) }]))
const EMPTY = { quantity: '', part: '' }

/** Good parts to make on one day: a row for each line, a column for each shift. */
export default function PlanGrid({ day, lines, parts, onChanged }) {
  const [plan, setPlan] = useState(null)
  const [cells, setCells] = useState({})
  const [message, setMessage] = useState('')
  const { run, busy, error } = useAction()
  useEffect(() => {
    let current = true // a slow answer must not replace a newer one
    run(async () => {
      const next = await getPlan(day)
      if (current) { setPlan(next); setCells(toCells(next.rows)) }
    })
    return () => { current = false }
  }, [day])

  const change = (id, part) => {
    setCells((now) => ({ ...now, [id]: { ...(now[id] ?? EMPTY), ...part } }))
    setMessage('')
    onChanged(true)
  }
  const copy = () => run(async () => {
    setMessage('')
    const last = await getLastPlan(day)
    const starts = plan.shifts.map((s) => s.start)
    setCells(toCells(last.rows.filter((r) => starts.includes(r.shift_start))))
    onChanged(true)
    setMessage(`Copied from ${dayText(last.day)}. Press Save plan to keep it.`)
  })
  const submit = (event) => {
    event.preventDefault()
    run(async () => {
      setMessage('')
      const rows = lines.flatMap((line) => plan.shifts.flatMap((shift) => {
        const { quantity, part } = cells[key(line.id, shift.start)] ?? EMPTY
        if (!quantity && part) throw new Error(`${line.name}, ${shift.name}: enter how many parts to make.`)
        return quantity ? [{ plc_id: line.id, shift_start: shift.start, quantity: Number(quantity), part_id: part ? Number(part) : null }] : []
      }))
      await savePlan(day, rows)
      onChanged(false)
      setMessage('Plan saved.')
    })
  }
  if (!plan) return error ? <Notice kind="error">{error}</Notice> : null
  if (!plan.shifts.length) return <Notice>There are no shifts on this day.</Notice>
  const total = (start) => lines.reduce((sum, line) => sum + (Number(cells[key(line.id, start)]?.quantity) || 0), 0)
  return (
    <form className="stack" onSubmit={submit}>
      <div className="scroll">
        <table className="plan">
          <thead><tr><th>Line</th>{plan.shifts.map((s) => <th key={s.start}>{s.name}<small>{s.start.slice(0, 5)} to {s.end.slice(0, 5)}</small></th>)}</tr></thead>
          <tbody>
            {lines.map((line) => (
              <tr key={line.id}>
                <th scope="row">{line.name}</th>
                {plan.shifts.map((s) => {
                  const id = key(line.id, s.start)
                  const cell = cells[id] ?? EMPTY
                  const choices = parts.filter((p) => (p.plc_id == null || p.plc_id === line.id) && (p.is_active || String(p.id) === cell.part))
                  return (
                    <td key={s.start}>
                      <input type="number" min="1" max="10000000" step="1" placeholder="No target" value={cell.quantity}
                        aria-label={`${line.name}, ${s.name}: good parts`} onChange={(e) => change(id, { quantity: e.target.value })} />
                      <select value={cell.part} aria-label={`${line.name}, ${s.name}: part`} onChange={(e) => change(id, { part: e.target.value })}>
                        <option value="">Any part</option>
                        {choices.map((p) => <option key={p.id} value={p.id}>{p.number}</option>)}
                      </select>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
          <tfoot><tr><th scope="row">Total</th>{plan.shifts.map((s) => <td key={s.start}>{count(total(s.start))}</td>)}</tr></tfoot>
        </table>
      </div>
      <div className="row">
        <button className="primary" disabled={busy}>Save plan</button>
        <button type="button" onClick={copy} disabled={busy}>Copy the last plan</button>
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      {message && <Notice kind="success">{message}</Notice>}
    </form>
  )
}
