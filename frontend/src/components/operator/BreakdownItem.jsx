import { useState } from 'react'
import { setBreakdownReason } from '../../api/operator.js'
import { useAction } from '../../hooks/useAction.js'
import { clock, duration } from '../../utils/format.js'

export default function BreakdownItem({ breakdown: b, reasons, onChanged }) {
  const [choosing, setChoosing] = useState(false)
  const { run, busy, error } = useAction()
  const choose = (id) => run(async () => { await setBreakdownReason(b.id, id); setChoosing(false); await onChanged() })
  const open = b.editable && (choosing || !b.reason)
  const seconds = ((b.ended_at ? Date.parse(b.ended_at) : Date.now()) - Date.parse(b.started_at)) / 1000
  return (
    <div className="entry">
      <div className="row spread">
        <span><strong>{b.reason ?? (b.state === 'stopped' ? 'Stopped, no reason yet' : 'No reason yet')}</strong><br />
          <span className="muted">{clock(b.started_at)}, {b.ended_at ? duration(seconds) : `still stopped after ${duration(seconds)}`}</span></span>
        {b.editable && b.reason && <button onClick={() => setChoosing(!choosing)}>{choosing ? 'Cancel' : 'Change'}</button>}
      </div>
      {open && (reasons.length
        ? <div className="choices">{reasons.map((r) => <button key={r.id} disabled={busy} onClick={() => choose(r.id)}>{r.text}</button>)}</div>
        : <p className="muted">No breakdown reasons are set up. Ask an admin to add them.</p>)}
      {error && <p className="bad">{error}</p>}
    </div>
  )
}
