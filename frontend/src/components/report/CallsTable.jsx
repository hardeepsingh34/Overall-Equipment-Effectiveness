import { count, duration } from '../../utils/format.js'

const time = (seconds) => (seconds == null ? '–' : duration(seconds))

export default function CallsTable({ calls }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Machine</th><th>Call</th><th className="end">Calls</th><th className="end">Average until answered</th><th className="end">Average until solved</th></tr></thead>
        <tbody>
          {calls.map((c) => (
            <tr key={c.machine + c.kind}><td>{c.machine}</td><td>{c.kind}</td><td className="end">{count(c.count)}</td>
              <td className="end">{time(c.answer_sec)}</td><td className="end">{time(c.solve_sec)}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
