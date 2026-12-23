import { useState } from 'react'
import { deleteReason, updateReason } from '../../api/settings.js'
import { useAction } from '../../hooks/useAction.js'
import { CATEGORIES } from '../../utils/losses.js'

export default function ReasonRow({ reason, machine, onChanged }) {
  const [text, setText] = useState(reason.text)
  const [category, setCategory] = useState(reason.category ?? '')
  const { run, busy, error } = useAction()
  const save = (is_active) => run(async () => { await updateReason(reason.id, { text, is_active, category: category || null }); await onChanged() })
  return (
    <tr className={reason.is_active ? '' : 'off'}>
      <td>{reason.code}</td>
      <td>
        <input aria-label={`Text for code ${reason.code}`} value={text} maxLength={120} onChange={(e) => setText(e.target.value)} />
        {error && <div className="bad">{error}</div>}
      </td>
      {reason.kind === 'breakdown' && (
        <td>
          <select aria-label={`Category for code ${reason.code}`} value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">No category</option>{CATEGORIES.map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </select>
        </td>
      )}
      <td>{machine}</td>
      <td className="end">
        <div className="row actions">
          <button disabled={busy || !text.trim() || (text === reason.text && category === (reason.category ?? ''))} onClick={() => save(reason.is_active)}>Save</button>
          <button disabled={busy} onClick={() => save(!reason.is_active)}>{reason.is_active ? 'Hide' : 'Show'}</button>
          <button disabled={busy} onClick={() => run(async () => { await deleteReason(reason.id); await onChanged() })}>Delete</button>
        </div>
      </td>
    </tr>
  )
}
