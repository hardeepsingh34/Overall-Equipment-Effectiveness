import { answerCall, callForHelp, closeCall } from '../../api/operator.js'
import { useAction } from '../../hooks/useAction.js'
import { clock } from '../../utils/format.js'
import Notice from '../common/Notice.jsx'

const KINDS = [['maintenance', 'Maintenance'], ['material', 'Material'], ['quality', 'Quality'], ['supervisor', 'Supervisor']]

/** Calls for help, which appear on the big screens until they are solved. */
export default function AndonPanel({ data, onChanged }) {
  const { run, busy, error } = useAction()
  const act = (work) => run(async () => { try { await work() } finally { await onChanged() } })
  const free = KINDS.filter(([kind]) => !data.calls.some((c) => c.kind === kind))
  return (
    <section className="card">
      <h2>Call for help</h2>
      {data.calls.map((c) => (
        <div className="row spread" key={c.id}>
          <div>
            <strong>{c.text}</strong>
            <div className={c.answered ? 'muted' : 'bad'}>
              Called at {clock(c.since)}. {c.answered ? `${c.answered_by ?? 'Somebody'} is coming.` : 'Nobody has answered yet.'}
            </div>
          </div>
          <div className="row">
            {!c.answered && <button className="primary" disabled={busy} onClick={() => act(() => answerCall(c.id))}>I am coming</button>}
            <button disabled={busy} onClick={() => act(() => closeCall(c.id))}>Solved</button>
          </div>
        </div>
      ))}
      {free.length > 0 && (
        <div className="choices">
          {free.map(([kind, text]) => <button key={kind} disabled={busy} onClick={() => act(() => callForHelp(data.machine_id, kind))}>{text}</button>)}
        </div>
      )}
      {error && <Notice kind="error">{error}</Notice>}
    </section>
  )
}
