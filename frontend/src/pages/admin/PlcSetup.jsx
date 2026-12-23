import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { deletePlc, getMapping, getPlc, readValues, saveMapping, updatePlc } from '../../api/plcs.js'
import Notice from '../../components/common/Notice.jsx'
import AutoPickup from '../../components/plc/AutoPickup.jsx'
import BlockViewer from '../../components/plc/BlockViewer.jsx'
import MappingTable from '../../components/plc/MappingTable.jsx'
import PlcForm from '../../components/plc/PlcForm.jsx'
import TagList from '../../components/plc/TagList.jsx'
import { useAction } from '../../hooks/useAction.js'
import { usePolling } from '../../hooks/usePolling.js'

const toTable = (fields, rows) => {
  const byField = Object.fromEntries(rows.map((r) => [r.field, r]))
  return Object.fromEntries(fields.map((f) => [f.name, {
    address: byField[f.name]?.address ?? '', data_type: byField[f.name]?.data_type ?? f.types[0],
    scale: byField[f.name]?.scale ?? 1,
  }]))
}
const toRows = (table) => Object.entries(table).filter(([, r]) => r.address.trim())
  .map(([field, r]) => ({ field, address: r.address.trim(), data_type: r.data_type, scale: Number(r.scale) || 1 }))

function Setup({ plc, mapping, onSaved }) {
  const { fields } = mapping
  const [rows, setRows] = useState(() => toTable(fields, mapping.rows))
  const [saved, setSaved] = useState(rows)
  const [values, setValues] = useState({})
  const [live, setLive] = useState(true)
  const [liveError, setLiveError] = useState('')
  const [message, setMessage] = useState('')
  const [tags, setTags] = useState(null)
  const [viewing, setViewing] = useState(null)
  const [confirming, setConfirming] = useState(false)
  const save = useAction()
  const remove = useAction()
  const navigate = useNavigate()
  const changed = JSON.stringify(toRows(rows)) !== JSON.stringify(toRows(saved))

  usePolling(async (stopped) => {
    const current = toRows(rows)
    if (!current.length) { setValues({}); setLiveError(''); return }
    try {
      const result = await readValues(plc.id, current)
      if (stopped()) return
      setValues(Object.fromEntries(result.map((r) => [r.field, r])))
      setLiveError('')
    } catch (e) {
      if (!stopped()) { setValues({}); setLiveError(e.message) }
    }
  }, 1500, live)

  const fill = (found, text) => {
    setRows(toTable(fields, found))
    setMessage(`${text} Nothing is saved until you press Save addresses.`)
  }
  const use = (field, picked) => {
    setRows((r) => ({ ...r, [field]: { address: picked.address, data_type: picked.data_type, scale: 1 } }))
    setMessage(`${fields.find((f) => f.name === field).label} now uses ${picked.address}. Press Save addresses to keep it.`)
  }
  const submit = () => save.run(async () => {
    setMessage('')
    await saveMapping(plc.id, toRows(rows))
    setSaved(rows)
    setMessage('Addresses saved.')
  })

  return (
    <>
      <div><Link to="/admin/plcs">All PLCs</Link></div>
      <section className="card">
        <h1>{plc.name}</h1>
        <PlcForm plc={plc} submitLabel="Save details"
          onSubmit={async (data) => { await onSaved(await updatePlc(plc.id, data)); return 'Details saved.' }} />
      </section>
      {plc.protocol === 's7' && <AutoPickup plcId={plc.id} onRows={fill} onTags={setTags} onView={setViewing} />}
      {viewing !== null && (
        <BlockViewer key={viewing} plcId={plc.id} db={viewing} fields={fields} onUse={use} onClose={() => setViewing(null)} />
      )}
      {tags && <TagList tags={tags} fields={fields} onUse={use} />}
      <section className="card">
        <div className="row spread">
          <h2>Addresses</h2>
          <label className="check"><input type="checkbox" checked={live} onChange={(e) => { setLive(e.target.checked); setValues({}) }} /> Show live values</label>
        </div>
        <p className="muted">Correct any address here. Only the total count is needed. Without a status code or running signal, the line counts as stopped when no parts arrive for a while. Leave unused fields empty.</p>
        {plc.protocol === 'modbus' && (
          <p className="muted">Write a holding register as HR0 or 40001 (both are the first one), an input register as IR0 or 30001,
            a coil as CO0 or 00001, a discrete input as DI0 or 10001, and one bit of a register as HR5.3. Use DINT for a count in two registers.</p>
        )}
        {message && <Notice kind="success">{message}</Notice>}
        {liveError && <Notice kind="error">{liveError}</Notice>}
        <MappingTable fields={fields} rows={rows} values={values}
          onChange={(name, row) => { setRows((r) => ({ ...r, [name]: row })); setMessage('') }} />
        <div className="row">
          <button className="primary" onClick={submit} disabled={save.busy || !changed}>Save addresses</button>
          <button onClick={() => { setRows(saved); setMessage('') }} disabled={!changed}>Undo changes</button>
        </div>
        {save.error && <Notice kind="error">{save.error}</Notice>}
      </section>
      <section className="card">
        <h2>Delete this PLC</h2>
        {confirming ? (
          <div className="row">
            <span>Delete {plc.name} and its addresses?</span>
            <button className="danger" disabled={remove.busy}
              onClick={() => remove.run(async () => { await deletePlc(plc.id); navigate('/admin/plcs') })}>Yes, delete</button>
            <button onClick={() => setConfirming(false)}>Cancel</button>
          </div>
        ) : <div><button onClick={() => setConfirming(true)}>Delete</button></div>}
        {remove.error && <Notice kind="error">{remove.error}</Notice>}
      </section>
    </>
  )
}

export default function PlcSetup() {
  const { id } = useParams()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    Promise.all([getPlc(id), getMapping(id)]).then(
      ([plc, mapping]) => setData({ plc, mapping }), (e) => setError(e.message))
  }, [id])

  const update = async (plc) => {
    // The fields allow other data types when the type of connection changes.
    const mapping = plc.protocol === data.plc.protocol ? data.mapping : await getMapping(id)
    setData({ plc, mapping })
  }

  if (error) return <><Notice kind="error">{error}</Notice><Link to="/admin/plcs">All PLCs</Link></>
  if (!data) return null
  return <Setup key={data.plc.id + data.plc.protocol} plc={data.plc} mapping={data.mapping} onSaved={update} />
}
