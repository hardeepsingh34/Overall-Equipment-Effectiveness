import { useRef, useState } from 'react'
import { testPlc } from '../../api/plcs.js'
import { useAction } from '../../hooks/useAction.js'
import Field from '../common/Field.jsx'
import Notice from '../common/Notice.jsx'

export const NEW_PLC = {
  name: '', ip_address: '', port: 102, rack: 0, slot: 1, enabled: true, display_order: 0,
  ideal_cycle_sec: null, stop_after_sec: 60, breakdown_reason_source: 'plc', reject_reason_source: 'plc',
}

function readForm(form) {
  const v = new FormData(form)
  const number = (name) => Number(v.get(name))
  return {
    name: v.get('name'), ip_address: v.get('ip_address').trim(),
    port: number('port'), rack: number('rack'), slot: number('slot'),
    display_order: number('display_order'), enabled: v.has('enabled'),
    ideal_cycle_sec: v.get('ideal_cycle_sec') ? number('ideal_cycle_sec') : null,
    stop_after_sec: number('stop_after_sec'),
    breakdown_reason_source: v.get('breakdown_reason_source'),
    reject_reason_source: v.get('reject_reason_source'),
  }
}

function SourceField({ label, name, value }) {
  return (
    <Field label={label}>
      <select name={name} defaultValue={value}>
        <option value="plc">Read from the PLC</option>
        <option value="operator">Entered by an operator</option>
      </select>
    </Field>
  )
}

/** Fields start from `plc`; give the form a new key to load another one. */
export default function PlcForm({ plc, submitLabel, onSubmit, onCancel }) {
  const form = useRef(null)
  const [message, setMessage] = useState('')
  const { run, busy, error } = useAction()

  const submit = (event) => {
    event.preventDefault()
    setMessage('')
    run(async () => setMessage((await onSubmit(readForm(form.current))) ?? ''))
  }
  const test = () => {
    setMessage('')
    if (!form.current.reportValidity()) return
    run(async () => {
      const { model } = await testPlc(readForm(form.current))
      setMessage(`Connected${model ? ` to ${model}` : ''}.`)
    })
  }

  return (
    <form ref={form} className="stack" onSubmit={submit}>
      <div className="fields">
        <Field label="Machine name" name="name" defaultValue={plc.name} maxLength={80} placeholder="Machine 1" />
        <Field label="IP address" name="ip_address" defaultValue={plc.ip_address} placeholder="192.168.0.11" />
        <Field label="Ideal cycle time (seconds per part)" name="ideal_cycle_sec" type="number" min="0.001"
          step="any" required={false} defaultValue={plc.ideal_cycle_sec ?? ''} hint="Used when no part is chosen. Leave empty if the PLC sends it" />
        <Field label="Stopped after (seconds without a part)" name="stop_after_sec" type="number" min="5" max="3600"
          defaultValue={plc.stop_after_sec} hint="Only for a line that sends no status. Slow parts always get two cycles" />
        <Field label="Position on the combined screen" name="display_order" type="number" min="0" max="1000"
          defaultValue={plc.display_order} />
        <SourceField label="Breakdown reasons" name="breakdown_reason_source" value={plc.breakdown_reason_source} />
        <SourceField label="Reject reasons" name="reject_reason_source" value={plc.reject_reason_source} />
      </div>
      <details>
        <summary>Connection details</summary>
        <div className="fields">
          <Field label="Rack" name="rack" type="number" min="0" max="7" defaultValue={plc.rack} hint="0 for an S7-1200" />
          <Field label="Slot" name="slot" type="number" min="0" max="31" defaultValue={plc.slot} hint="1 for an S7-1200" />
          <Field label="Port" name="port" type="number" min="1" max="65535" defaultValue={plc.port} />
        </div>
      </details>
      <label className="check"><input type="checkbox" name="enabled" defaultChecked={plc.enabled} /> Read this PLC</label>
      <div className="row">
        <button className="primary" disabled={busy}>{submitLabel}</button>
        <button type="button" onClick={test} disabled={busy}>Test connection</button>
        {onCancel && <button type="button" onClick={onCancel}>Cancel</button>}
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      {message && <Notice kind="success">{message}</Notice>}
    </form>
  )
}
