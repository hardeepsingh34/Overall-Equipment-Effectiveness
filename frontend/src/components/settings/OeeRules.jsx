import { useEffect, useState } from 'react'
import { getOeeSettings, saveOeeSettings } from '../../api/settings.js'
import { useAction } from '../../hooks/useAction.js'
import Notice from '../common/Notice.jsx'

export default function OeeRules() {
  const [settings, setSettings] = useState(null)
  const { run, busy, error } = useAction()
  useEffect(() => { run(async () => setSettings(await getOeeSettings())) }, [])
  const change = (next) => run(async () => { await saveOeeSettings(next); setSettings(next) })
  return (
    <section className="card">
      <h2>OEE calculation</h2>
      {settings && (
        <label className="check">
          <input type="checkbox" checked={settings.shutdown_reduces_oee} disabled={busy}
            onChange={(e) => change({ shutdown_reduces_oee: e.target.checked })} />
          A shutdown counts as lost time and lowers OEE
        </label>
      )}
      <p className="muted">Untick this if shutdowns are planned time off. It applies to the current shift onwards.</p>
      {error && <Notice kind="error">{error}</Notice>}
    </section>
  )
}
