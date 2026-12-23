import { useEffect, useState } from 'react'
import { getNetworks, scanNetwork } from '../../api/plcs.js'
import { useAction } from '../../hooks/useAction.js'
import Field from '../common/Field.jsx'
import Notice from '../common/Notice.jsx'

export default function ScanPanel({ onChoose }) {
  const [network, setNetwork] = useState('')
  const [protocol, setProtocol] = useState('s7')
  const [found, setFound] = useState(null)
  const { run, busy, error } = useAction()

  useEffect(() => {
    getNetworks().then((list) => setNetwork((n) => n || list[0] || ''), () => {})
  }, [])

  const submit = async (event) => {
    event.preventDefault()
    setFound(null)
    const result = await run(() => scanNetwork(network, protocol))
    if (result) setFound(result)
  }

  return (
    <section className="card">
      <h2>Scan for PLCs</h2>
      <form className="row" onSubmit={submit}>
        <Field label="Network" value={network} onChange={(e) => setNetwork(e.target.value)}
          placeholder="192.168.0.0/24" />
        <Field label="Look for">
          <select value={protocol} onChange={(e) => { setProtocol(e.target.value); setFound(null) }}>
            <option value="s7">Siemens PLCs</option>
            <option value="modbus">Modbus TCP devices</option>
          </select>
        </Field>
        <button className="primary" disabled={busy}>{busy ? 'Scanning…' : 'Scan'}</button>
      </form>
      <p className="muted">
        Enter the network your PLCs are on, such as 192.168.0.0/24. For the simulator, use 127.0.0.0/29.
      </p>
      {error && <Notice kind="error">{error}</Notice>}
      {found?.length === 0 && (
        <Notice>Nothing answered. Check that this PC is on the PLC network, or add the PLC by IP address.</Notice>
      )}
      {found?.length > 0 && (
        <div className="scroll">
          <table>
            <thead><tr><th>IP address</th><th>Device</th><th /></tr></thead>
            <tbody>
              {found.map((f) => (
                <tr key={f.ip}>
                  <td>{f.ip}</td>
                  <td>{f.is_plc ? f.model || (protocol === 'modbus' ? 'Modbus device' : 'PLC, model not given') : 'Port is open, but it did not answer as expected'}</td>
                  <td className="end">
                    {f.added_as ? `Added as ${f.added_as}`
                      : <button onClick={() => onChoose(f.ip, protocol)}>Add</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
