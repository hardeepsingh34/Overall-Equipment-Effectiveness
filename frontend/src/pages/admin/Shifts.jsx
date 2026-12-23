import { useCallback, useEffect, useState } from 'react'
import { deleteShifts, getShifts, saveShifts } from '../../api/settings.js'
import Field from '../../components/common/Field.jsx'
import Notice from '../../components/common/Notice.jsx'
import OeeRules from '../../components/settings/OeeRules.jsx'
import ShiftEditor from '../../components/settings/ShiftEditor.jsx'
import { useAction } from '../../hooks/useAction.js'
import { day } from '../../utils/format.js'
import { newKey } from '../../utils/key.js'

const short = (time) => time.slice(0, 5)
const toForm = (shifts) => shifts.map((s) => ({
  key: newKey(), name: s.name, working_days: s.working_days,
  start_time: short(s.start_time), end_time: short(s.end_time),
  breaks: s.breaks.map((b) => ({ key: newKey(), name: b.name, start_time: short(b.start_time), end_time: short(b.end_time) })),
}))
const EMPTY = () => ({ key: newKey(), name: '', start_time: '', end_time: '', working_days: 63, breaks: [] })

export default function Shifts() {
  const [data, setData] = useState(null)
  const [shifts, setShifts] = useState([])
  const [from, setFrom] = useState('')
  const [message, setMessage] = useState('')
  const { run, busy, error } = useAction()

  const load = useCallback(async () => {
    const next = await getShifts()
    setData(next)
    // Continue from the latest planned change, if there is one.
    const latest = next.upcoming.at(-1)
    setShifts(toForm((latest ?? next.current)?.shifts ?? []))
    setFrom(latest?.effective_from ?? next.earliest)
  }, [])
  useEffect(() => { run(load) }, [load])

  const submit = (event) => {
    event.preventDefault()
    setMessage('')
    run(async () => {
      await saveShifts({ effective_from: from, shifts })
      await load()
      setMessage(`Saved. These times apply from ${day(from)}.`)
    })
  }
  const cancel = (id) => run(async () => { await deleteShifts(id); await load(); setMessage('The planned change was removed.') })

  return (
    <>
      <form className="card" onSubmit={submit}>
        <h1>Shifts and breaks</h1>
        <p className="muted">Finished shifts keep the times they had, so changes never alter old results.</p>
        {data?.upcoming.map((s) => (
          <div className="row found" key={s.id}>
            <span>A change is planned from {day(s.effective_from)}: {s.shifts.map((x) => x.name).join(', ')}</span>
            <button type="button" disabled={busy} onClick={() => cancel(s.id)}>Remove</button>
          </div>
        ))}
        {shifts.map((shift, i) => (
          <ShiftEditor key={shift.key} shift={shift}
            onChange={(next) => { setShifts(shifts.map((s, n) => (n === i ? next : s))); setMessage('') }}
            onRemove={() => setShifts(shifts.filter((_, n) => n !== i))} />
        ))}
        <div><button type="button" onClick={() => setShifts([...shifts, EMPTY()])}>Add shift</button></div>
        <div className="row">
          <Field label="Use these times from" type="date" value={from} min={data?.earliest}
            onChange={(e) => setFrom(e.target.value)} />
          <button className="primary" disabled={busy || !shifts.length}>Save shifts</button>
        </div>
        {error && <Notice kind="error">{error}</Notice>}
        {message && <Notice kind="success">{message}</Notice>}
      </form>
      <OeeRules />
    </>
  )
}
