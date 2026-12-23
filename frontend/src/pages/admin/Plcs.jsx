import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { createPlc, listPlcs, PORTS } from '../../api/plcs.js'
import Notice from '../../components/common/Notice.jsx'
import PlcForm, { NEW_PLC } from '../../components/plc/PlcForm.jsx'
import ScanPanel from '../../components/plc/ScanPanel.jsx'

export default function Plcs() {
  const [plcs, setPlcs] = useState(null)
  const [error, setError] = useState('')
  const [draft, setDraft] = useState(null)
  const navigate = useNavigate()
  const load = useCallback(() => listPlcs().then(setPlcs, (e) => setError(e.message)), [])
  useEffect(() => { load() }, [load])

  const add = async (plc) => {
    const created = await createPlc(plc)
    navigate(`/admin/plcs/${created.id}`)
  }
  const start = (ip_address = '', protocol = 's7') => {
    const next = (plcs?.length ?? 0) + 1
    setDraft({ ...NEW_PLC, ip_address, protocol, port: PORTS[protocol], name: `Machine ${next}`, display_order: next })
  }

  return (
    <>
      <section className="card">
        <div className="row spread"><h1>PLCs</h1><button onClick={() => start()}>Add by IP address</button></div>
        {error && <Notice kind="error">{error}</Notice>}
        {plcs?.length === 0 && <p className="muted">No PLCs yet. Scan the network below, or add one by IP address.</p>}
        {plcs?.length > 0 && (
          <div className="scroll">
            <table>
              <thead><tr><th>Name</th><th>IP address</th><th>Connection</th><th>Addresses</th><th>Reading</th><th /></tr></thead>
              <tbody>
                {plcs.map((p) => (
                  <tr key={p.id}>
                    <td>{p.name}</td><td>{p.ip_address}</td><td>{p.protocol === 'modbus' ? `Modbus, unit ${p.unit_id}` : 'Siemens S7'}</td>
                    <td>{p.mapped ? 'Set up' : 'Not set up'}</td><td>{p.enabled ? 'On' : 'Off'}</td>
                    <td className="end"><Link to={`/admin/plcs/${p.id}`}>Set up</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {draft && (
        <section className="card">
          <h2>Add a PLC</h2>
          <PlcForm key={draft.ip_address + draft.protocol} plc={draft} submitLabel="Add PLC" onSubmit={add} onCancel={() => setDraft(null)} />
        </section>
      )}
      <ScanPanel onChoose={start} />
    </>
  )
}
