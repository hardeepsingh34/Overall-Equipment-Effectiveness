import { clock, count, percent } from '../../utils/format.js'

export default function HoursTable({ hours }) {
  return (
    <div className="scroll short">
      <table>
        <thead><tr><th>Hour</th><th>Shift</th><th>Machine</th><th className="end">Good parts</th><th className="end">Target</th><th className="end">Rejected</th><th className="end">OEE</th></tr></thead>
        <tbody>
          {hours.map((h) => (
            <tr key={h.machine + h.start}><td>{clock(h.start)}</td><td>{h.shift}</td><td>{h.machine}</td>
              <td className="end">{count(h.good)}</td><td className="end">{h.target == null ? '–' : count(Math.round(h.target))}</td>
              <td className="end">{count(h.rejected)}</td><td className="end">{percent(h.oee)}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
