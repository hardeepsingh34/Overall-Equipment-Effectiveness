import { useCallback, useEffect, useState } from 'react'
import { listPlcs } from '../../api/plcs.js'
import { addReason, getReasons } from '../../api/settings.js'
import Field from '../../components/common/Field.jsx'
import Notice from '../../components/common/Notice.jsx'
import ReasonRow from '../../components/settings/ReasonRow.jsx'
import { useAction } from '../../hooks/useAction.js'
import { CATEGORIES } from '../../utils/losses.js'

function ReasonList({ kind, title, hint, reasons, plcs, onChanged }) {
  const { run, busy, error } = useAction()
  const names = Object.fromEntries(plcs.map((p) => [p.id, p.name]))
  const submit = (event) => {
    event.preventDefault()
    const form = event.currentTarget
    const v = new FormData(form)
    run(async () => {
      await addReason({ kind, code: Number(v.get('code')), text: v.get('text'), category: v.get('category') || null, plc_id: v.get('plc') ? Number(v.get('plc')) : null })
      form.reset()
      await onChanged()
    })
  }
  return (
    <section className="card">
      <h2>{title}</h2>
      <p className="muted">{hint}</p>
      {reasons.length > 0 && (
        <div className="scroll">
          <table className="reasons">
            <thead><tr><th>Code</th><th>Text shown</th>{kind === 'breakdown' && <th>Category</th>}<th>Machine</th><th /></tr></thead>
            <tbody>{reasons.map((r) => (
              <ReasonRow key={r.id} reason={r} machine={r.plc_id ? names[r.plc_id] : 'All'} onChanged={onChanged} />
            ))}</tbody>
          </table>
        </div>
      )}
      <form className="row" onSubmit={submit}>
        <Field label="Code" name="code" type="number" min="1" max={kind === 'reject' ? 10 : 32767} />
        <Field label="Text" name="text" maxLength={120} />
        {kind === 'breakdown' && (
          <Field label="Category">
            <select name="category"><option value="">No category</option>
              {CATEGORIES.map(([value, name]) => <option key={value} value={value}>{name}</option>)}</select>
          </Field>
        )}
        <Field label="Machine">
          <select name="plc"><option value="">All machines</option>
            {plcs.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
        </Field>
        <button disabled={busy}>Add</button>
      </form>
      {error && <Notice kind="error">{error}</Notice>}
    </section>
  )
}

export default function Reasons() {
  const [data, setData] = useState(null)
  const { run, error } = useAction()
  const load = useCallback(async () => {
    const [reasons, plcs] = await Promise.all([getReasons(), listPlcs()])
    setData({ reasons, plcs })
  }, [])
  useEffect(() => { run(load) }, [load])
  const list = (kind) => ({ kind, plcs: data.plcs, onChanged: load, reasons: data.reasons.filter((r) => r.kind === kind) })
  return (
    <>
      <h1>Reasons</h1>
      {error && <Notice kind="error">{error}</Notice>}
      {data && (
        <>
          <ReasonList {...list('breakdown')} title="Loss reasons"
            hint="Why a machine stopped, in four categories. Operators choose from this list. If a PLC sends reasons, the code is its number, and new codes appear here by themselves." />
          <ReasonList {...list('reject')} title="Reject reasons"
            hint="Codes 1 to 10 match the PLC's reject counters 1 to 10." />
        </>
      )}
    </>
  )
}
