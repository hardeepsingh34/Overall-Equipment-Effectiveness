import { useState } from 'react'
import { Link } from 'react-router'
import { getLive } from '../../api/oee.js'
import Notice from '../../components/common/Notice.jsx'
import MachineCard from '../../components/oee/MachineCard.jsx'
import { usePolling } from '../../hooks/usePolling.js'
import { clock } from '../../utils/format.js'

export default function Live() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  usePolling(async (stopped) => {
    try {
      const next = await getLive()
      if (!stopped()) { setData(next); setError('') }
    } catch (e) {
      if (!stopped()) setError(e.message)
    }
  }, 2000, true)

  return (
    <>
      <div className="row spread wide">
        <h1>Live</h1>
        {data && (
          <span className="muted">
            {data.shift ? `${data.shift.name} shift, ${clock(data.shift.start)} to ${clock(data.shift.end)}` : 'No shift is on now'}
          </span>
        )}
      </div>
      {error && <Notice kind="error">{error} The figures below may be out of date.</Notice>}
      {data && !data.collector_running && (
        <Notice kind="error">The collector is not running, so nothing is being recorded. Start it with: python -m app.cli run</Notice>
      )}
      {data?.machines.length === 0 && <Notice>No PLCs are set up yet. <Link to="/admin/plcs">Add your first PLC</Link>.</Notice>}
      {data && (
        <div className="cards">
          {data.machines.map((m) => <MachineCard key={m.id} machine={m} now={data.time} />)}
        </div>
      )}
    </>
  )
}
