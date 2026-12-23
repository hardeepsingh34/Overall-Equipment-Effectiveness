import { useState } from 'react'
import { api } from './api.js'

const pad = (n) => String(n).padStart(2, '0')
const today = () => {
  const d = new Date()
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

function useSubmit(refresh) {
  const [state, setState] = useState({ busy: false, ok: '', error: '' })
  const run = async (request, message) => {
    setState({ busy: true, ok: '', error: '' })
    try {
      await api(...request)
    } catch (err) {
      setState({ busy: false, ok: '', error: err.message })
      return false
    }
    await refresh()
    setState({ busy: false, ok: message, error: '' })
    return true
  }
  const status = (
    <div aria-live="polite">
      {state.ok && <p className="note ok">{state.ok}</p>}
      {state.error && <p className="note error">{state.error}</p>}
    </div>
  )
  return [run, state.busy, status]
}

function NumberField({ name, label, ...props }) {
  return (
    <label className="field"><span>{label}</span>
      <input type="number" name={name} required min="0" step="1" {...props} />
    </label>
  )
}

function RecordForm({ options, refresh }) {
  const [run, busy, status] = useSubmit(refresh)
  const submit = async (e) => {
    e.preventDefault()
    const form = e.currentTarget
    const v = Object.fromEntries(new FormData(form))
    const stops = Object.fromEntries(
      options.reasons.map((r) => [r, Number(v[`stop:${r}`])]).filter(([, m]) => m > 0))
    const saved = await run(['records', { method: 'POST', body: {
      date: v.date, shift: v.shift, machine: v.machine, planned_min: Number(v.planned),
      total_count: Number(v.total), good_count: Number(v.good), stops,
    } }], `Saved ${v.machine}, ${v.shift} shift, ${v.date}.`)
    if (saved) {
      // Keep the date and shift, since the next entry is usually another machine.
      form.elements.total.value = ''
      form.elements.good.value = ''
      options.reasons.forEach((r) => { form.elements[`stop:${r}`].value = 0 })
    }
  }
  return (
    <form className="card" onSubmit={submit}>
      <h2>Shift record</h2>
      <div className="fields">
        <label className="field"><span>Date</span>
          <input type="date" name="date" required defaultValue={today()} max={today()} /></label>
        <label className="field"><span>Shift</span>
          <select name="shift">{options.shifts.map((s) => <option key={s}>{s}</option>)}</select></label>
        <label className="field"><span>Machine</span>
          <select name="machine">{options.machines.map((m) => <option key={m}>{m}</option>)}</select></label>
        <NumberField name="planned" label="Planned minutes (shift less breaks)" defaultValue={450} min="1" max="1440" />
        <NumberField name="total" label="Total parts" />
        <NumberField name="good" label="Good parts" />
      </div>
      <h3>Downtime (minutes)</h3>
      <div className="fields">
        {options.reasons.map((r) => (
          <NumberField key={r} name={`stop:${r}`} label={r} defaultValue={0} max="1440" />
        ))}
      </div>
      <button className="primary" disabled={busy}>Save record</button>
      {status}
    </form>
  )
}

function MachineForm({ refresh }) {
  const [run, busy, status] = useSubmit(refresh)
  const submit = async (e) => {
    e.preventDefault()
    const form = e.currentTarget
    const v = Object.fromEntries(new FormData(form))
    const added = await run(['machines', { method: 'POST',
      body: { name: v.name, ideal_cycle_sec: Number(v.cycle) } }], `Added ${v.name.trim()}.`)
    if (added) form.reset()
  }
  return (
    <form className="card" onSubmit={submit}>
      <h2>Add a machine</h2>
      <div className="fields">
        <label className="field"><span>Machine name</span>
          <input name="name" required maxLength={80} /></label>
        <NumberField name="cycle" label="Ideal cycle time (seconds per part)" min="0.01" step="any" />
      </div>
      <button disabled={busy}>Add machine</button>
      {status}
    </form>
  )
}

function SampleData({ count, refresh }) {
  const [run, busy, status] = useSubmit(refresh)
  const [sure, setSure] = useState(false)
  return (
    <section className="card">
      <h2>Sample data</h2>
      {count > 0 ? (
        <>
          <p>{count.toLocaleString('en-GB')} records are made up. Removing them keeps machines and any records you entered.</p>
          <p><label><input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} />
            {' '}Yes, permanently delete the sample records</label></p>
          <button disabled={!sure || busy}
            onClick={() => run(['sample', { method: 'DELETE' }], 'Sample data removed.')}>Remove sample data</button>
        </>
      ) : <p className="muted">There is no sample data.</p>}
      {status}
    </section>
  )
}

export default function EnterData({ options, refresh }) {
  return (
    <div className="results">
      {options.machines.length
        ? <RecordForm options={options} refresh={refresh} />
        : <p className="note">Add a machine first, then you can enter shift records.</p>}
      <MachineForm refresh={refresh} />
      <SampleData count={options.sample_count} refresh={refresh} />
    </div>
  )
}
