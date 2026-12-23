import { useState } from 'react'
import { addPart, deletePart, updatePart } from '../../api/planning.js'
import { useAction } from '../../hooks/useAction.js'
import Field from '../common/Field.jsx'
import Notice from '../common/Notice.jsx'

function PartRow({ part, line, onChanged }) {
  const [number, setNumber] = useState(part.number)
  const [cycle, setCycle] = useState(String(part.ideal_cycle_sec))
  const { run, busy, error } = useAction()
  const save = (is_active) => run(async () => {
    await updatePart(part.id, { ...part, number, ideal_cycle_sec: Number(cycle), is_active })
    await onChanged()
  })
  const changed = number !== part.number || Number(cycle) !== part.ideal_cycle_sec
  return (
    <tr className={part.is_active ? '' : 'off'}>
      <td>
        <input aria-label="Part number" value={number} maxLength={60} onChange={(e) => setNumber(e.target.value)} />
        {error && <div className="bad">{error}</div>}
      </td>
      <td><input aria-label={`Ideal cycle time for ${part.number}`} type="number" min="0.001" step="any" value={cycle} onChange={(e) => setCycle(e.target.value)} /></td>
      <td>{line}</td>
      <td className="end">
        <div className="row actions">
          <button disabled={busy || !changed || !number.trim() || !(Number(cycle) > 0)} onClick={() => save(part.is_active)}>Save</button>
          <button disabled={busy} onClick={() => save(!part.is_active)}>{part.is_active ? 'Hide' : 'Show'}</button>
          <button disabled={busy} onClick={() => run(async () => { await deletePart(part.id); await onChanged() })}>Delete</button>
        </div>
      </td>
    </tr>
  )
}

export default function PartList({ parts, lines, onChanged }) {
  const { run, busy, error } = useAction()
  const names = Object.fromEntries(lines.map((l) => [l.id, l.name]))
  const submit = (event) => {
    event.preventDefault()
    const form = event.currentTarget
    const v = new FormData(form)
    run(async () => {
      await addPart({ number: v.get('number'), ideal_cycle_sec: Number(v.get('cycle')), plc_id: v.get('line') ? Number(v.get('line')) : null })
      form.reset()
      await onChanged()
    })
  }
  return (
    <section className="card">
      <h2>Parts</h2>
      <p className="muted">Operators choose the part they are running, and its ideal cycle time is then used for Performance. If a part runs at
        a different speed on one line, add it again for that line. A new cycle time only applies to parts made from then on.</p>
      {parts.length > 0 && (
        <div className="scroll">
          <table className="reasons">
            <thead><tr><th>Part number</th><th>Ideal cycle time (seconds)</th><th>Line</th><th /></tr></thead>
            <tbody>{parts.map((p) => <PartRow key={p.id} part={p} line={p.plc_id ? names[p.plc_id] : 'All'} onChanged={onChanged} />)}</tbody>
          </table>
        </div>
      )}
      <form className="row" onSubmit={submit}>
        <Field label="Part number" name="number" maxLength={60} />
        <Field label="Ideal cycle time (seconds)" name="cycle" type="number" min="0.001" max="86400" step="any" />
        <Field label="Line">
          <select name="line"><option value="">All lines</option>{lines.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}</select>
        </Field>
        <button disabled={busy}>Add</button>
      </form>
      {error && <Notice kind="error">{error}</Notice>}
    </section>
  )
}
