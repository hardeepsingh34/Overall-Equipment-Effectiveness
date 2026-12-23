import { useEffect, useState } from 'react'
import { getOeeSettings, saveOeeSettings } from '../../api/settings.js'
import { useAction } from '../../hooks/useAction.js'
import Field from '../common/Field.jsx'
import Notice from '../common/Notice.jsx'

export default function OeeRules() {
  const [settings, setSettings] = useState(null)
  const { run, busy, error } = useAction()
  useEffect(() => { run(async () => setSettings(await getOeeSettings())) }, [])
  const change = (next) => run(async () => { await saveOeeSettings(next); setSettings(next) })
  return (
    <section className="card">
      <h2>OEE and alerts</h2>
      {settings && (
        <label className="check">
          <input type="checkbox" checked={settings.shutdown_reduces_oee} disabled={busy}
            onChange={(e) => change({ ...settings, shutdown_reduces_oee: e.target.checked })} />
          A shutdown counts as lost time and lowers OEE
        </label>
      )}
      <p className="muted">Untick this if shutdowns are planned time off. It applies to the current shift onwards.</p>
      {settings && (
        <form className="row" onSubmit={(e) => { e.preventDefault(); change({ ...settings, andon_after_min: Number(new FormData(e.currentTarget).get('andon')) }) }}>
          <Field label="Alert on the screens after a stop of (minutes)" name="andon" type="number" min="0" max="480"
            defaultValue={settings.andon_after_min} hint="0 for no alerts. Calls for help are always shown" />
          <button disabled={busy}>Save</button>
        </form>
      )}
      {error && <Notice kind="error">{error}</Notice>}
    </section>
  )
}
