import { useState } from 'react'
import { deleteReason, updateReason } from '../../api/settings.js'
import { useAction } from '../../hooks/useAction.js'

export default function ReasonRow({ reason, machine, onChanged }) {
  const [text, setText] = useState(reason.text)
  const { run, busy, error } = useAction()
  const save = (is_active) => run(async () => { await updateReason(reason.id, { text, is_active }); await onChanged() })
  return (
    <tr className={reason.is_active ? '' : 'off'}>
      <td>{reason.code}</td>
      <td>
        <input aria-label={`Text for code ${reason.code}`} value={text} maxLength={120} onChange={(e) => setText(e.target.value)} />
        {error && <div className="bad">{error}</div>}
      </td>
      <td>{machine}</td>
      <td className="end">
        <div className="row actions">
          <button disabled={busy || !text.trim() || text === reason.text} onClick={() => save(reason.is_active)}>Save</button>
          <button disabled={busy} onClick={() => save(!reason.is_active)}>{reason.is_active ? 'Hide' : 'Show'}</button>
          <button disabled={busy} onClick={() => run(async () => { await deleteReason(reason.id); await onChanged() })}>Delete</button>
        </div>
      </td>
    </tr>
  )
}
