import { useState } from 'react'
import UseAddress from './UseAddress.jsx'

const SHOWN = 200

export default function TagList({ tags, fields, onUse }) {
  const [filter, setFilter] = useState('')
  const [picked, setPicked] = useState(null)
  const matches = tags.filter((t) => t.name.toLowerCase().includes(filter.toLowerCase()))
  return (
    <section className="card">
      <h2>Imported tags</h2>
      <p className="muted">If a match is missing or wrong, pick the right tag here.</p>
      <input aria-label="Filter tags" placeholder="Filter by name" value={filter} onChange={(e) => setFilter(e.target.value)} />
      {picked && <UseAddress picked={picked} fields={fields} onUse={onUse} />}
      <div className="scroll short">
        <table>
          <thead><tr><th>Name</th><th>Address</th><th>Type</th><th /></tr></thead>
          <tbody>
            {matches.slice(0, SHOWN).map((t) => (
              <tr key={t.name}>
                <td>{t.name}</td><td>{t.address}</td><td>{t.data_type}</td>
                <td className="end"><button type="button" onClick={() => setPicked(t)}>Pick</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {matches.length > SHOWN && <p className="muted">Showing {SHOWN} of {matches.length}. Filter to see the rest.</p>}
    </section>
  )
}
