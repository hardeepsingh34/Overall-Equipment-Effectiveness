import { useEffect, useState } from 'react'
import { listDisplays } from '../../api/displays.js'
import { getVersion, openEditor } from '../../api/editor.js'
import { useAction } from '../../hooks/useAction.js'
import Field from '../common/Field.jsx'
import { adapted, CATALOGUE } from './catalogue.js'

const when = (iso) => new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })

/** Shown when no component is chosen: add components, or start from another layout. */
export default function ScreenPanel({ info, onAdd, onReplace }) {
  const [others, setOthers] = useState([])
  const { run, busy, error } = useAction()
  useEffect(() => {
    run(async () => setOthers((await listDisplays()).displays.filter((d) => d.slug !== info.slug)))
  }, [info.slug])
  const copyFrom = (slug) => run(async () => {
    const other = await openEditor(slug)
    onReplace(adapted(other.layout, other.plc_id))
  })
  return (
    <div className="stack">
      <h2>Add a component</h2>
      <div className="palette">
        {Object.entries(CATALOGUE).map(([type, { label }]) => <button key={type} onClick={() => onAdd(type)}>{label}</button>)}
      </div>
      <h2>Start from</h2>
      <Field label="Copy another screen" hint="The machine changes to this screen's machine. You can undo it.">
        <select value="" disabled={busy} onChange={(e) => copyFrom(e.target.value)}>
          <option value="" disabled>Choose a screen</option>
          {others.map((d) => <option key={d.slug} value={d.slug}>{d.name}</option>)}
        </select>
      </Field>
      <button onClick={() => onReplace(info.default_layout)}>Use the default design</button>
      {info.versions.length > 0 && (
        <>
          <h2>Published versions</h2>
          <ul className="plain">
            {info.versions.map((v) => (
              <li key={v.version}>
                <span>{when(v.created_at)}{v.created_by && `, ${v.created_by}`}{v.status === 'published' && ' (on the LED)'}</span>
                <button className="cell" disabled={busy} onClick={() => run(async () => onReplace(await getVersion(info.slug, v.version)))}>Load</button>
              </li>
            ))}
          </ul>
        </>
      )}
      {error && <p className="bad">{error}</p>}
    </div>
  )
}
