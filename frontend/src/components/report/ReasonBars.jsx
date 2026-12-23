const SHOWN = 8

/** Reasons added up over machines, largest first. rows: [{ reason, amount, note }] */
export default function ReasonBars({ rows, show }) {
  const sums = new Map()
  rows.forEach(({ reason, amount, count }) => {
    const now = sums.get(reason) ?? { reason, amount: 0, count: 0 }
    sums.set(reason, { reason, amount: now.amount + amount, count: now.count + (count ?? 0) })
  })
  const sorted = [...sums.values()].sort((a, b) => b.amount - a.amount)
  if (!sorted.length) return <p className="muted">None in this period.</p>
  const total = sorted.reduce((sum, r) => sum + r.amount, 0)
  const rest = sorted.slice(SHOWN)
  const shown = rest.length ? [...sorted.slice(0, SHOWN), { reason: `${rest.length} other reasons`,
    amount: rest.reduce((s, r) => s + r.amount, 0), count: rest.reduce((s, r) => s + r.count, 0) }] : sorted
  const most = Math.max(...shown.map((r) => r.amount))
  return (
    <div className="stack">
      {shown.map((r) => (
        <div key={r.reason} className="reason-bar">
          <span>{r.reason}</span>
          <span><strong>{show(r.amount)}</strong> <span className="muted">{Math.round((r.amount / total) * 100)}%{r.count > 0 && `, ${r.count}×`}</span></span>
          <div style={{ width: `${(r.amount / most) * 100}%` }} />
        </div>
      ))}
    </div>
  )
}
