import { duration, percent } from '../../utils/format.js'

/** From planned time down to fully productive time. steps: [{ name, seconds, is_total }] */
export default function Waterfall({ steps }) {
  const planned = steps[0].seconds
  let level = 0
  const bars = steps.map((s) => {
    const from = s.is_total ? 0 : level
    level = s.is_total ? s.seconds : level + s.seconds
    return { ...s, low: Math.min(from, level), high: Math.max(from, level) }
  })
  const top = Math.max(...bars.map((b) => b.high))
  return (
    <div className="waterfall">
      {bars.map((b) => (
        <div key={b.name} className={b.is_total ? 'step total' : 'step'}>
          <span>{b.name}</span>
          <div className="track" aria-hidden="true">
            <div className={b.is_total ? '' : b.seconds > 0 ? 'gain' : 'loss'}
              style={{ left: `${(b.low / top) * 100}%`, width: `${((b.high - b.low) / top) * 100}%` }} />
          </div>
          <span className="end">{b.is_total ? '' : b.seconds > 0 ? '+' : '−'}{duration(Math.abs(b.seconds))}
            <small> {percent(Math.abs(b.seconds) / planned)}</small></span>
        </div>
      ))}
    </div>
  )
}
