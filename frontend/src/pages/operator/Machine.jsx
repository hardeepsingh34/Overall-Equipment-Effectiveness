import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { getMachineShift } from '../../api/operator.js'
import Notice from '../../components/common/Notice.jsx'
import AndonPanel from '../../components/operator/AndonPanel.jsx'
import BreakdownItem from '../../components/operator/BreakdownItem.jsx'
import PartPicker from '../../components/operator/PartPicker.jsx'
import RejectForm from '../../components/operator/RejectForm.jsx'
import { usePolling } from '../../hooks/usePolling.js'
import { clock } from '../../utils/format.js'

export default function Machine() {
  const { id } = useParams()
  const [choice, setChoice] = useState('current')
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  const load = async (stopped = () => false) => {
    try {
      const next = await getMachineShift(id, choice)
      if (!stopped()) { setData(next); setError('') }
    } catch (e) {
      if (!stopped()) setError(e.message)
    }
  }
  usePolling(load, 3000, `${id}:${choice}`)
  const pick = (next) => { setData(null); setChoice(next) }

  return (
    <>
      <Link to="/operator">All machines</Link>
      <div className="row spread wide">
        <h1>{data?.machine_name}</h1>
        <div className="row" role="group" aria-label="Shift">
          <button aria-pressed={choice === 'current'} onClick={() => pick('current')}>This shift</button>
          <button aria-pressed={choice === 'previous'} onClick={() => pick('previous')}>Last shift</button>
        </div>
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      {data && choice === 'current' && <AndonPanel data={data} onChanged={() => load()} />}
      {data && choice === 'current' && <PartPicker data={data} onChanged={() => load()} />}
      {data && !data.shift && <Notice>{choice === 'current' ? 'No shift is on now.' : 'There is no earlier shift.'}</Notice>}
      {data?.shift && (
        <>
          <p className="muted">{data.shift.name} shift, {clock(data.shift.start)} to {clock(data.shift.end)}</p>
          <section className="card">
            <h2>Breakdowns and stops</h2>
            {!data.breakdowns.length && <p className="muted">No breakdowns or stops in this shift.</p>}
            {data.breakdowns.map((b) => <BreakdownItem key={b.id} breakdown={b} reasons={data.breakdown_reasons} onChanged={() => load()} />)}
          </section>
          {data.rejects_by_operator && <RejectForm data={data} choice={choice} onChanged={() => load()} />}
        </>
      )}
    </>
  )
}
