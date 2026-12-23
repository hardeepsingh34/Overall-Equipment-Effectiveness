import { useCallback, useEffect, useState } from 'react'
import { getParts } from '../../api/planning.js'
import { listPlcs } from '../../api/plcs.js'
import Field from '../../components/common/Field.jsx'
import Notice from '../../components/common/Notice.jsx'
import PartList from '../../components/planning/PartList.jsx'
import PlanGrid from '../../components/planning/PlanGrid.jsx'
import { useAction } from '../../hooks/useAction.js'

const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

export default function Plan() {
  const [day, setDay] = useState(() => iso(new Date()))
  const [data, setData] = useState(null)
  const [unsaved, setUnsaved] = useState(false)
  const { run, error } = useAction()
  const load = useCallback(async () => {
    const [parts, lines] = await Promise.all([getParts(), listPlcs()])
    setData({ parts, lines })
  }, [])
  useEffect(() => { run(load) }, [load])
  return (
    <>
      <h1>Production plan</h1>
      {error && <Notice kind="error">{error}</Notice>}
      {data && (
        <>
          <section className="card">
            <h2>Targets</h2>
            <p className="muted">Enter the good parts to make on each line in each shift. Leave a box empty if there is no target.
              A night shift belongs to the day it starts.</p>
            <div className="row">
              <Field label="Day" type="date" value={day} disabled={unsaved} onChange={(e) => e.target.value && setDay(e.target.value)}
                hint={unsaved ? 'Save the plan before you choose another day' : undefined} />
            </div>
            {data.lines.length ? <PlanGrid key={day} day={day} lines={data.lines} parts={data.parts} onChanged={setUnsaved} />
              : <Notice>Add a PLC first. Each one is a line.</Notice>}
          </section>
          <PartList parts={data.parts} lines={data.lines} onChanged={load} />
        </>
      )}
    </>
  )
}
