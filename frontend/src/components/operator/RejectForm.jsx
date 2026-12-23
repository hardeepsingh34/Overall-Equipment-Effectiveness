import { useState } from 'react'
import { addReject, deleteReject } from '../../api/operator.js'
import { useAction } from '../../hooks/useAction.js'
import { clock, count } from '../../utils/format.js'
import Field from '../common/Field.jsx'
import Notice from '../common/Notice.jsx'

export default function RejectForm({ data, choice, onChanged }) {
  const [quantity, setQuantity] = useState('1')
  const { run, busy, error } = useAction()
  const add = (reason_id) => run(async () => {
    const value = Number(quantity)
    if (!Number.isInteger(value) || value < 1) throw new Error('Enter how many parts were rejected.')
    await addReject(data.machine_id, { shift: choice, reason_id, quantity: value })
    setQuantity('1')
    await onChanged()
  })
  const remove = (id) => run(async () => { await deleteReject(id); await onChanged() })
  const missing = data.rejected - data.explained
  return (
    <section className="card">
      <h2>Rejects</h2>
      <p className={missing > 0 ? 'bad' : 'muted'}>
        {count(data.rejected)} of {count(data.total)} parts rejected.{missing > 0 && ` ${count(missing)} still need a reason.`}
      </p>
      <Field label="How many parts" type="number" inputMode="numeric" min="1" step="1" value={quantity} onChange={(e) => setQuantity(e.target.value)} />
      {data.reject_reasons.length ? (
        <>
          <p>Tap the reason to save:</p>
          <div className="choices">{data.reject_reasons.map((r) => <button key={r.id} disabled={busy} onClick={() => add(r.id)}>{r.text}</button>)}</div>
        </>
      ) : <p className="muted">No reject reasons are set up. Ask an admin to add them.</p>}
      {error && <Notice kind="error">{error}</Notice>}
      {data.reject_entries.map((e) => (
        <div className="entry row spread" key={e.id}>
          <span><strong>{count(e.quantity)} × {e.reason}</strong><br /><span className="muted">{clock(e.recorded_at)}{e.username && `, ${e.username}`}</span></span>
          <button disabled={busy} onClick={() => remove(e.id)}>Delete</button>
        </div>
      ))}
    </section>
  )
}
