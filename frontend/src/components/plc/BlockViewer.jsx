import { useState } from 'react'
import { viewBlock } from '../../api/plcs.js'
import { usePolling } from '../../hooks/usePolling.js'
import Notice from '../common/Notice.jsx'
import UseAddress from './UseAddress.jsx'

const PAGE = 200
const real = (v) => (v === null ? '' : v !== 0 && (Math.abs(v) >= 1e7 || Math.abs(v) < 1e-3) ? v.toExponential(2) : v.toFixed(3))

/** Live raw contents of a block, for finding a value whose address is unknown. */
export default function BlockViewer({ plcId, db, fields, onUse, onClose }) {
  const [start, setStart] = useState(0)
  const [view, setView] = useState(null)
  const [error, setError] = useState('')
  const [picked, setPicked] = useState(null)

  usePolling(async (stopped) => {
    try {
      const next = await viewBlock(plcId, db, start)
      if (!stopped()) { setView(next); setError('') }
    } catch (e) {
      if (!stopped()) setError(e.message)
    }
  }, 1500, `${db}:${start}`)

  const cell = (label, address, data_type) => (
    <button type="button" className={picked?.address === address && picked.data_type === data_type ? 'cell picked' : 'cell'}
      title={`${address} as ${data_type}`} onClick={() => setPicked({ address, data_type })}>{label}</button>
  )

  return (
    <section className="card">
      <div className="row spread"><h2>DB{db}, live contents</h2><button onClick={onClose}>Close</button></div>
      <p className="muted">
        Each row shows the same bytes read as different types. Watch for the number that matches your machine, then click it.
      </p>
      {error && <Notice kind="error">{error}</Notice>}
      {picked && <UseAddress picked={picked} fields={fields} onUse={onUse} />}
      {view && (
        <>
          <div className="scroll short">
            <table className="block">
              <thead><tr><th>Byte</th><th>INT</th><th>DINT</th><th>REAL</th><th>Bits .0 to .7, then the next byte</th></tr></thead>
              <tbody>
                {view.cells.map((c) => (
                  <tr key={c.offset}>
                    <th scope="row">{c.offset}</th>
                    <td>{c.int_value !== null && cell(c.int_value, `DB${db}.DBW${c.offset}`, 'INT')}</td>
                    <td>{c.dint_value !== null && cell(c.dint_value, `DB${db}.DBD${c.offset}`, 'DINT')}</td>
                    <td>{c.real_value !== null && cell(real(c.real_value), `DB${db}.DBD${c.offset}`, 'REAL')}</td>
                    <td className="bits">{c.bits.map((on, i) => (
                      <span key={i}>{cell(on ? '1' : '0', `DB${db}.DBX${c.offset + (i >> 3)}.${i % 8}`, 'BOOL')}</span>
                    ))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {view.size > PAGE && (
            <div className="row">
              <button disabled={start === 0} onClick={() => setStart(start - PAGE)}>Previous</button>
              <button disabled={start + PAGE >= view.size} onClick={() => setStart(start + PAGE)}>Next</button>
              <span className="muted">Block size: {view.size.toLocaleString('en-GB')} bytes</span>
            </div>
          )}
        </>
      )}
    </section>
  )
}
