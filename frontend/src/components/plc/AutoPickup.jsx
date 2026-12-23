import { useState } from 'react'
import { importSource, searchBlocks } from '../../api/plcs.js'
import { useAction } from '../../hooks/useAction.js'
import Field from '../common/Field.jsx'
import Notice from '../common/Notice.jsx'

function Search({ plcId, onRows, onView }) {
  const [blocks, setBlocks] = useState(null)
  const { run, busy, error } = useAction()
  const submit = async (event) => {
    event.preventDefault()
    const v = new FormData(event.currentTarget)
    setBlocks(null)
    const found = await run(() => searchBlocks(plcId, Number(v.get('first')), Number(v.get('last'))))
    if (!found) return
    setBlocks(found)
    const standard = found.filter((b) => b.rows.length)
    if (standard.length === 1) onRows(standard[0].rows, `Filled in from the standard OEE block, DB${standard[0].db_number}.`)
  }
  return (
    <div className="stack">
      <h3>Search the PLC</h3>
      <p className="muted">Finds readable data blocks. The standard OEE block fills in every field by itself.</p>
      <form className="row" onSubmit={submit}>
        <Field label="From DB" name="first" type="number" min="1" max="65535" defaultValue={1} />
        <Field label="To DB" name="last" type="number" min="1" max="65535" defaultValue={200} />
        <button disabled={busy}>{busy ? 'Searching…' : 'Search'}</button>
      </form>
      {error && <Notice kind="error">{error}</Notice>}
      {blocks?.length === 0 && (
        <Notice>No block could be read. Check that PUT/GET is allowed and optimized block access is off.</Notice>
      )}
      {blocks?.map((b) => (
        <div className="row found" key={b.db_number}>
          <span><strong>DB{b.db_number}</strong> {b.size.toLocaleString('en-GB')} bytes{b.rows.length > 0 && ', standard OEE block'}</span>
          <button type="button" onClick={() => onView(b.db_number)}>View contents</button>
          {b.rows.length > 0 && (
            <button type="button" onClick={() => onRows(b.rows, `Filled in from DB${b.db_number}.`)}>Use</button>
          )}
        </div>
      ))}
    </div>
  )
}

function Import({ plcId, onRows, onTags }) {
  const { run, busy, error } = useAction()
  const submit = async (event) => {
    event.preventDefault()
    const v = new FormData(event.currentTarget)
    const result = await run(async () => importSource(plcId, Number(v.get('db')), await v.get('file').text()))
    if (!result) return
    onTags(result.tags)
    onRows(result.rows, `Read ${result.tag_count} tags and matched ${result.rows.length} fields by name. Check each one.`)
  }
  return (
    <div className="stack">
      <h3>Import from TIA Portal</h3>
      <p className="muted">In TIA Portal, right-click the block and choose Generate source from blocks. The number is not in the file.</p>
      <form className="row" onSubmit={submit}>
        <Field label="Source file (.db)" name="file" type="file" accept=".db,.scl,.txt" />
        <Field label="DB number" name="db" type="number" min="1" max="65535" />
        <button disabled={busy}>Import</button>
      </form>
      {error && <Notice kind="error">{error}</Notice>}
    </div>
  )
}

export default function AutoPickup(props) {
  return (
    <section className="card">
      <h2>Fill in automatically</h2>
      <div className="two"><Search {...props} /><Import {...props} /></div>
    </section>
  )
}
