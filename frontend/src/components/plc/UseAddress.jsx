import { useState } from 'react'

/** Lets the user send a picked address to one of the OEE fields. */
export default function UseAddress({ picked, fields, onUse }) {
  const allowed = fields.filter((f) => f.types.includes(picked.data_type))
  const [chosen, setChosen] = useState('')
  const field = allowed.some((f) => f.name === chosen) ? chosen : allowed[0]?.name
  return (
    <div className="row found">
      <span><strong>{picked.address}</strong> as {picked.data_type}{picked.name && `, ${picked.name}`}</span>
      <select aria-label="Field" value={field} onChange={(e) => setChosen(e.target.value)}>
        {allowed.map((f) => <option key={f.name} value={f.name}>{f.label}</option>)}
      </select>
      <button type="button" onClick={() => onUse(field, picked)}>Use for this field</button>
    </div>
  )
}
