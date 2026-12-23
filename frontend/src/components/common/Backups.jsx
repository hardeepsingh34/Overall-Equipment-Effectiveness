import { makeBackup } from '../../api/system.js'
import { useAction } from '../../hooks/useAction.js'
import Notice from './Notice.jsx'

const LATE = 2 * 86400000
const when = (iso) => new Date(iso).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })

export default function Backups({ folder, backups, onChanged }) {
  const { run, busy, error } = useAction()
  const last = backups[0]
  return (
    <section className="card">
      <h2>Backups</h2>
      <p className="muted">A backup is made every day while the app is running, and the last 30 are kept. Copy them to another
        disk as well, in case this PC fails.</p>
      {(!last || Date.now() - Date.parse(last.made_at) > LATE) && (
        <Notice kind="error">{last ? 'The last backup is more than two days old.' : 'There is no backup yet.'}</Notice>
      )}
      <dl className="facts">
        <dt>Last backup</dt><dd>{last ? `${when(last.made_at)}, ${(last.size / 1e6).toFixed(1)} MB` : 'None'}</dd>
        <dt>Backups kept</dt><dd>{backups.length}</dd>
        <dt>Folder</dt><dd className="path">{folder}</dd>
      </dl>
      <div className="row"><button disabled={busy} onClick={() => run(async () => { await makeBackup(); await onChanged() })}>
        {busy ? 'Backing up…' : 'Back up now'}</button></div>
      {error && <Notice kind="error">{error}</Notice>}
    </section>
  )
}
