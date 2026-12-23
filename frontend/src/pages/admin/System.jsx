import { useEffect, useState } from 'react'
import { getStatus } from '../../api/system.js'
import Backups from '../../components/common/Backups.jsx'
import Notice from '../../components/common/Notice.jsx'
import MailSettings from '../../components/settings/MailSettings.jsx'

export default function System() {
  const [status, setStatus] = useState(null)
  const [error, setError] = useState('')
  const load = () => getStatus().then(setStatus, (e) => setError(e.message))
  useEffect(() => { load() }, [])

  return (
    <>
    <section className="card">
      <h1>System</h1>
      {error && <Notice kind="error">{error}</Notice>}
      {status && (
        <dl className="facts">
          <dt>Database</dt><dd>Connected, PostgreSQL {status.database_version}</dd>
          <dt>Database tables</dt>
          <dd>{status.schema_current ? 'Up to date' : 'Out of date. Run: python -m app.cli migrate'}</dd>
          <dt>PLCs set up</dt><dd>{status.plc_count}</dd>
        </dl>
      )}
    </section>
    {status && <Backups folder={status.backup_folder} backups={status.backups} onChanged={load} />}
    <MailSettings />
    </>
  )
}
