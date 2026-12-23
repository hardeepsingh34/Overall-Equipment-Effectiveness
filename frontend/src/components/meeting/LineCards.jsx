import { count, duration, percent } from '../../utils/format.js'

const LOSSES = 3

function largest(losses, machine) {
  const sums = {}
  losses.filter((x) => x.machine === machine).forEach((x) => { sums[x.reason] = (sums[x.reason] ?? 0) + x.seconds })
  return Object.entries(sums).sort((a, b) => b[1] - a[1]).slice(0, LOSSES)
}

/** One card for each line: how it did, and what cost the most time. */
export default function LineCards({ report }) {
  return (
    <div className="lines">
      {report.machines.map((m) => {
        const losses = largest(report.losses, m.machine)
        return (
          <section className="card" key={m.machine_id}>
            <h2>{m.machine}</h2>
            <dl className="figures">
              <div className="main"><dt>OEE</dt><dd>{percent(m.oee)}</dd></div>
              <div><dt>Good parts</dt><dd>{count(m.good)}</dd></div>
              <div><dt>Of target</dt><dd>{percent(m.attainment, 0)}</dd></div>
              <div><dt>Scrap</dt><dd>{m.total ? percent(m.rejected / m.total) : '–'}</dd></div>
            </dl>
            <div>
              <h3>Largest losses</h3>
              {!losses.length && <p className="muted">None</p>}
              <ul className="plain">{losses.map(([reason, seconds]) => <li key={reason}><span>{reason}</span><span>{duration(seconds)}</span></li>)}</ul>
            </div>
          </section>
        )
      })}
    </div>
  )
}
