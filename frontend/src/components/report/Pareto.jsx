const SHOWN = 10
const VITAL = 0.8

/** Adds up rows with the same name, largest first, with each one's share and the share up to there. */
function ranked(rows) {
  const sums = new Map()
  rows.forEach(({ name, amount, count }) => {
    const now = sums.get(name) ?? { name, amount: 0, count: 0 }
    sums.set(name, { name, amount: now.amount + amount, count: now.count + (count ?? 0) })
  })
  const sorted = [...sums.values()].sort((a, b) => b.amount - a.amount)
  const rest = sorted.slice(SHOWN)
  const shown = rest.length > 1 ? [...sorted.slice(0, SHOWN), { name: `${rest.length} others`,
    amount: rest.reduce((s, r) => s + r.amount, 0), count: rest.reduce((s, r) => s + r.count, 0) }] : sorted
  const total = sorted.reduce((sum, r) => sum + r.amount, 0)
  let before = 0
  return shown.map((r) => {
    const row = { ...r, share: r.amount / total, vital: before / total < VITAL }
    before += r.amount
    return { ...row, upTo: before / total }
  })
}

const whole = (share) => `${Math.round(share * 100)}%`

/** rows: [{ name, amount, count }]. With onPick, a row can be chosen. */
export default function Pareto({ heading, rows, show, picked, onPick }) {
  const list = ranked(rows.filter((r) => r.amount > 0))
  if (!list.length) return <p className="muted">None in this period.</p>
  const most = Math.max(...list.map((r) => r.amount))
  const counted = list.some((r) => r.count)
  return (
    <div className="scroll">
      <table className="pareto">
        <thead><tr><th>{heading}</th><th aria-hidden="true" /><th className="end">Amount</th>{counted && <th className="end">Stops</th>}<th className="end">Share</th><th className="end">Up to here</th></tr></thead>
        <tbody>
          {list.map((r) => (
            <tr key={r.name} className={picked === r.name ? 'picked' : ''}>
              <th scope="row">{onPick ? <button aria-pressed={picked === r.name} onClick={() => onPick(picked === r.name ? null : r.name)}>{r.name}</button> : r.name}</th>
              <td className="bar" aria-hidden="true"><div className={r.vital ? '' : 'minor'} style={{ width: `${(r.amount / most) * 100}%` }} /></td>
              <td className="end"><strong>{show(r.amount)}</strong></td>
              {counted && <td className="end">{r.count}</td>}
              <td className="end">{whole(r.share)}</td>
              <td className="end">{whole(r.upTo)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
