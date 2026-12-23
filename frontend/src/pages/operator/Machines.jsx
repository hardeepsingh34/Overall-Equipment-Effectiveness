import { useState } from 'react'
import { Link } from 'react-router'
import { getMachines } from '../../api/operator.js'
import Notice from '../../components/common/Notice.jsx'
import { usePolling } from '../../hooks/usePolling.js'
import { STATES } from '../../utils/states.js'

export default function Machines() {
  const [machines, setMachines] = useState(null)
  const [error, setError] = useState('')
  usePolling(async (stopped) => {
    try {
      const next = await getMachines()
      if (!stopped()) { setMachines(next); setError('') }
    } catch (e) {
      if (!stopped()) setError(e.message)
    }
  }, 3000, true)
  return (
    <>
      <h1>Choose your machine</h1>
      {error && <Notice kind="error">{error}</Notice>}
      {machines?.length === 0 && <Notice>No machines are set up yet.</Notice>}
      <div className="cards">
        {machines?.map((m) => (
          <Link className="card pick" key={m.id} to={`/operator/${m.id}`}>
            <span className="row spread">
              <strong>{m.name}</strong>
              <span className={`state ${m.state}`}>{STATES[m.state].icon} {STATES[m.state].label}</span>
            </span>
            {m.calls > 0 && <span className="bad">{m.calls} open call{m.calls > 1 ? 's' : ''} for help</span>}
            {m.part && <span>Running part: {m.part}</span>}
            <span className={m.missing_reasons ? 'bad' : 'muted'}>
              {m.missing_reasons ? `${m.missing_reasons} stop${m.missing_reasons > 1 ? 's' : ''} without a reason` : 'All stops have a reason'}
            </span>
          </Link>
        ))}
      </div>
    </>
  )
}
