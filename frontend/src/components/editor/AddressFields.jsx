import { useState } from 'react'
import { readAddress } from '../../api/editor.js'
import { useAction } from '../../hooks/useAction.js'
import Field from '../common/Field.jsx'

const TYPES = ['BOOL', 'BYTE', 'INT', 'WORD', 'DINT', 'DWORD', 'REAL']

/** An input that is applied when it is left, so half-typed values are never saved. */
function Late({ value, onApply, ...input }) {
  return <input {...input} key={value} defaultValue={value ?? ''}
    onBlur={(e) => { if (e.target.value !== String(value ?? '')) onApply(e.target.value) }}
    onKeyDown={(e) => { if (e.key === 'Enter') e.currentTarget.blur() }} />
}

export default function AddressFields({ props, plcId, onChange }) {
  const [result, setResult] = useState(null)
  const { run, busy, error } = useAction()
  const change = (part) => { setResult(null); onChange(part) }
  const number = (name) => (text) => {
    const value = text.trim() === '' ? undefined : Number(text)
    if (value === undefined || Number.isFinite(value)) change({ [name]: value })
  }
  const test = () => run(async () => {
    setResult(null)
    setResult(await readAddress(plcId, props.address, props.data_type))
  })
  const isBool = props.data_type === 'BOOL'
  return (
    <>
      <Field label="Address" hint={isBool ? 'For example DB20.DBX4.0, or CO5 for Modbus' : 'For example DB20.DBD8 (REAL, DINT), DB20.DBW8 (INT, WORD), or HR8 for Modbus'}>
        <Late name="address" maxLength={40} value={props.address} onApply={(v) => change({ address: v.trim().toUpperCase() })} />
      </Field>
      <Field label="Data type">
        <select value={props.data_type} onChange={(e) => change({ data_type: e.target.value,
          decimals: e.target.value === 'REAL' ? 1 : undefined })}>
          {TYPES.map((t) => <option key={t}>{t}</option>)}
        </select>
      </Field>
      <div className="row">
        <button disabled={busy || !props.address || plcId == null} onClick={test}>{busy ? 'Reading…' : 'Test address'}</button>
        {result && !result.error && <strong>PLC sends: {String(result.value)}</strong>}
      </div>
      {(error || result?.error) && <p className="bad">{error || result.error}</p>}
      {plcId == null && <p className="bad">Choose a machine first.</p>}
      {isBool ? (
        <div className="pair">
          <Field label="Text when on"><Late maxLength={80} placeholder="On" value={props.on} onApply={(v) => change({ on: v || undefined })} /></Field>
          <Field label="Text when off"><Late maxLength={80} placeholder="Off" value={props.off} onApply={(v) => change({ off: v || undefined })} /></Field>
        </div>
      ) : (
        <div className="pair">
          <Field label="Multiply by"><Late type="number" step="any" placeholder="1" value={props.scale} onApply={number('scale')} /></Field>
          <Field label="Then add"><Late type="number" step="any" placeholder="0" value={props.offset} onApply={number('offset')} /></Field>
          <Field label="Unit"><Late maxLength={20} placeholder="°C, bar…" value={props.unit} onApply={(v) => change({ unit: v || undefined })} /></Field>
          <Field label="Decimals">
            <select value={props.decimals ?? 0} onChange={(e) => change({ decimals: Number(e.target.value) })}>
              {[0, 1, 2, 3, 4].map((n) => <option key={n}>{n}</option>)}
            </select>
          </Field>
        </div>
      )}
    </>
  )
}
