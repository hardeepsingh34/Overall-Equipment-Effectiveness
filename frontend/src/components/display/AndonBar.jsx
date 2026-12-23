import { duration } from '../../utils/format.js'

const SHOWN = 4

/** What this screen must call out: its own machine, or every machine on the combined screen. */
export function callsFor(live, plcId) {
  const calls = []
  live.machines.filter((m) => plcId == null || m.id === plcId).forEach((m) => {
    (m.calls || []).forEach((c) => calls.push({ ...c, machine: m.name, key: `${m.id}-${c.kind}` }))
  })
  // Calls that nobody has answered come first, then the oldest.
  return calls.sort((a, b) => a.answered - b.answered || Date.parse(a.since) - Date.parse(b.since))
}

export default function AndonBar({ calls, now, width, height }) {
  const shown = calls.slice(0, calls.length > SHOWN ? SHOWN - 1 : SHOWN)
  const more = calls.length - shown.length
  const w = width / (shown.length + (more ? 1 : 0))
  const size = (text, share) => Math.floor(Math.max(8, Math.min(height * share, (w * 0.92) / (text.length * 0.6))))
  const box = { width: w, height }
  return (
    <div className="led-andon" role="alert" style={{ width, height }}>
      {shown.map((c) => {
        const title = `${c.machine}: ${c.text}`
        const time = duration((Date.parse(now) - Date.parse(c.since)) / 1000)
        const detail = c.answered_by ? `${time}, ${c.answered_by} is coming` : time
        return (
          <div key={c.key} className={`led-call${c.answered ? ' led-answered' : ''}`} style={box}>
            <div className="led-middle">
              <div className="led-row" style={{ fontSize: size(title, 0.42), fontWeight: 700, lineHeight: 1.2 }}>{title}</div>
              <div className="led-row" style={{ fontSize: size(detail, 0.28), lineHeight: 1.2 }}>{detail}</div>
            </div>
          </div>
        )
      })}
      {more > 0 && (
        <div className="led-call" style={box}>
          <div className="led-middle" style={{ fontSize: size(`${more} more calls`, 0.42), fontWeight: 700 }}>{more} more calls</div>
        </div>
      )}
    </div>
  )
}
