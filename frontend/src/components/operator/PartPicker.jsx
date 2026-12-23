import { useState } from 'react'
import { setRunningPart } from '../../api/operator.js'
import { useAction } from '../../hooks/useAction.js'
import { count } from '../../utils/format.js'
import Notice from '../common/Notice.jsx'

/** Which part the line is running now. It decides the ideal cycle time. */
export default function PartPicker({ data, onChanged }) {
  const [choosing, setChoosing] = useState(false)
  const { run, busy, error } = useAction()
  const choose = (id) => run(async () => { await setRunningPart(data.machine_id, id); setChoosing(false); await onChanged() })
  const planned = data.parts.find((p) => p.id === data.planned_part_id)
  if (!data.parts.length && !data.part) return null
  return (
    <section className="card">
      <div className="row spread">
        <div><h2>Running part</h2><strong>{data.part ?? 'Not chosen yet'}</strong></div>
        <button onClick={() => setChoosing(!choosing)}>{choosing ? 'Cancel' : 'Change'}</button>
      </div>
      {data.target && <p className="muted">Planned for this shift: {count(data.target)} good parts{planned && ` of ${planned.number}`}</p>}
      {planned && planned.id !== data.part_id && !choosing && (
        <div className="row"><span className="bad">The plan is for {planned.number}.</span>
          <button className="primary" disabled={busy} onClick={() => choose(planned.id)}>Start {planned.number}</button></div>
      )}
      {choosing && (
        <>
          <p>Tap the part when the line starts making it:</p>
          <div className="choices">
            {data.parts.map((p) => <button key={p.id} disabled={busy} aria-pressed={p.id === data.part_id} onClick={() => choose(p.id)}>{p.number}</button>)}
            {data.part && <button disabled={busy} onClick={() => choose(null)}>No part</button>}
          </div>
        </>
      )}
      {error && <Notice kind="error">{error}</Notice>}
    </section>
  )
}
