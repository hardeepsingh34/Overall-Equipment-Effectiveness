import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router'
import { listDisplays, updateDisplay } from '../../api/displays.js'
import { listPlcs } from '../../api/plcs.js'
import Notice from '../../components/common/Notice.jsx'
import { useAction } from '../../hooks/useAction.js'

function ScreenRow({ screen, plcs, url, onChanged }) {
  const [name, setName] = useState(screen.name)
  const { run, busy, error } = useAction()
  const save = (plc_id) => run(async () => { await updateDisplay(screen.slug, { name, plc_id }); await onChanged() })
  return (
    <tr>
      <td>
        <div className="row actions left">
          <input aria-label={`Name of screen ${screen.slug}`} value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
          <button disabled={busy || !name.trim() || name === screen.name} onClick={() => save(screen.plc_id)}>Save</button>
        </div>
        {error && <div className="bad">{error}</div>}
      </td>
      <td>{screen.kind === 'overview' ? 'All machines' : (
        <select aria-label={`Machine on screen ${screen.slug}`} disabled={busy} value={screen.plc_id ?? ''}
          onChange={(e) => save(e.target.value ? Number(e.target.value) : null)}>
          <option value="">Choose a machine</option>
          {plcs.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>)}
      </td>
      <td><a href={`/display/${screen.slug}`} target="_blank" rel="noreferrer">{url}/display/{screen.slug}</a></td>
      <td className="end"><Link to={`/admin/screens/${screen.slug}`}>Edit design</Link></td>
    </tr>
  )
}

export default function Screens() {
  const [data, setData] = useState(null)
  const { run, error } = useAction()
  const load = useCallback(async () => {
    const [list, plcs] = await Promise.all([listDisplays(), listPlcs()])
    setData({ ...list, plcs })
  }, [])
  useEffect(() => { run(load) }, [load])
  const url = data && `http://${data.addresses[0] ?? 'this-pc'}:${data.port}`

  return (
    <section className="card">
      <h1>LED screens</h1>
      <p className="muted">Open the address in the browser of each LED screen. No login is needed, and a screen can only show data.</p>
      {error && <Notice kind="error">{error}</Notice>}
      {data && !data.open_to_network && (
        <Notice kind="error">Only this PC can open these pages now. To let the screens connect, set OEE_HOST=0.0.0.0 in backend/.env and restart.</Notice>
      )}
      {data && (
        <div className="scroll">
          <table>
            <thead><tr><th>Screen</th><th>Shows</th><th>Address</th><th /></tr></thead>
            <tbody>{data.displays.map((s) => <ScreenRow key={s.slug} screen={s} plcs={data.plcs} url={url} onChanged={load} />)}</tbody>
          </table>
        </div>
      )}
      {data?.addresses.length > 1 && (
        <p className="muted">This PC has more than one network address: {data.addresses.join(', ')}. Use the one on the same network as the screens.</p>
      )}
    </section>
  )
}
