import Field from '../common/Field.jsx'
import { newKey } from '../../utils/key.js'

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

/** Edits one shift. working_days has one bit per day, Monday first. */
export default function ShiftEditor({ shift, onChange, onRemove }) {
  const change = (part) => onChange({ ...shift, ...part })
  const changeBreak = (index, part) =>
    change({ breaks: shift.breaks.map((b, i) => (i === index ? { ...b, ...part } : b)) })
  const overnight = shift.start_time && shift.end_time && shift.end_time < shift.start_time
  return (
    <fieldset className="shift">
      <legend>{shift.name || 'New shift'}</legend>
      <div className="row">
        <Field label="Name" value={shift.name} maxLength={50} onChange={(e) => change({ name: e.target.value })} />
        <Field label="Starts" type="time" value={shift.start_time} onChange={(e) => change({ start_time: e.target.value })} />
        <Field label={overnight ? 'Ends (next day)' : 'Ends'} type="time" value={shift.end_time}
          onChange={(e) => change({ end_time: e.target.value })} />
        <button type="button" onClick={onRemove}>Remove shift</button>
      </div>
      <div className="row days" role="group" aria-label="Working days">
        {DAYS.map((name, i) => (
          <label className="check" key={name}>
            <input type="checkbox" checked={Boolean(shift.working_days >> i & 1)}
              onChange={() => change({ working_days: shift.working_days ^ (1 << i) })} /> {name}
          </label>
        ))}
      </div>
      {shift.breaks.map((b, i) => (
        <div className="row" key={b.key}>
          <Field label="Break" value={b.name} maxLength={50} onChange={(e) => changeBreak(i, { name: e.target.value })} />
          <Field label="From" type="time" value={b.start_time} onChange={(e) => changeBreak(i, { start_time: e.target.value })} />
          <Field label="To" type="time" value={b.end_time} onChange={(e) => changeBreak(i, { end_time: e.target.value })} />
          <button type="button" onClick={() => change({ breaks: shift.breaks.filter((_, n) => n !== i) })}>Remove break</button>
        </div>
      ))}
      <div>
        <button type="button" onClick={() => change({ breaks: [...shift.breaks,
          { key: newKey(), name: 'Break', start_time: '', end_time: '' }] })}>Add break</button>
      </div>
    </fieldset>
  )
}
