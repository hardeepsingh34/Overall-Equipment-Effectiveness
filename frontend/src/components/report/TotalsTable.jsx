import { count, duration, percent } from '../../utils/format.js'

const COLUMNS = [['OEE', (t) => percent(t.oee)], ['Availability', (t) => percent(t.availability)],
  ['Performance', (t) => percent(t.performance)], ['Quality', (t) => percent(t.quality)],
  ['Total', (t) => count(t.total)], ['Rejected', (t) => count(t.rejected)],
  ['Target', (t) => count(t.target)], ['Reached', (t) => percent(t.attainment)],
  ['Running', (t) => duration(t.run_sec)], ['Stopped', (t) => duration(t.stopped_sec)], ['Breakdown', (t) => duration(t.breakdown_sec)],
  ['No data', (t) => duration(t.no_data_sec)]]

/** keys: [[heading, row => text]] name each row; the OEE figures follow. */
export default function TotalsTable({ keys, rows }) {
  return (
    <div className="scroll short">
      <table>
        <thead><tr>{keys.map(([h]) => <th key={h}>{h}</th>)}{COLUMNS.map(([h]) => <th key={h} className="end">{h}</th>)}</tr></thead>
        <tbody>
          {rows.map((row) => (
            <tr key={keys.map(([, text]) => text(row)).join('|')}>
              {keys.map(([h, text]) => <td key={h}>{text(row)}</td>)}
              {COLUMNS.map(([h, text]) => <td key={h} className="end">{text(row)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
