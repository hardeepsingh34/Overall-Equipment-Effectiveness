import { useState } from 'react'
import { useWidth } from '../../hooks/useWidth.js'
import { count, percent } from '../../utils/format.js'
import { UNITS } from '../../utils/period.js'

const HEIGHT = 240
const PAD = { left: 60, right: 12, top: 14, bottom: 28 }

/** 1, 2, 2.5 or 5 times a power of ten, so the scale has clean steps. */
function roundUp(value) {
  const power = 10 ** Math.floor(Math.log10(value))
  return [1, 2, 2.5, 5, 10].map((n) => n * power).find((n) => n >= value)
}

/** Good parts in each period as bars, with a line across at the target. Only shifts with a target count. */
export default function TargetBars({ periods, unit = 'day' }) {
  const [holder, width] = useWidth()
  const [hovered, setHovered] = useState(null)
  const rows = periods.filter((p) => p.target)
  if (!rows.length) return <p className="muted" ref={holder}>No targets in this period. Enter them on the Plan page.</p>
  const step = roundUp(Math.max(...rows.map((r) => Math.max(r.target, r.target_good))) / 4)
  const top = step * 4
  const slot = (width - PAD.left - PAD.right) / rows.length
  const bar = Math.min(44, slot * 0.6)
  const x = (i) => PAD.left + (i + 0.5) * slot
  const y = (value) => PAD.top + (1 - value / top) * (HEIGHT - PAD.top - PAD.bottom)
  const every = Math.max(1, Math.ceil(64 / slot))
  const chosen = rows[hovered]
  return (
    <div>
      <div className="legend"><span><i className="good" /> Good parts</span><span><i className="target" /> Target</span></div>
      <div className="trend" ref={holder}>
        {width > 0 && (
          <svg width={width} height={HEIGHT} role="img" aria-label={`Good parts and target for each ${unit}`} onPointerLeave={() => setHovered(null)}>
            {[0, 1, 2, 3, 4].map((n) => (
              <g key={n}>
                <line className="grid" x1={PAD.left} x2={width - PAD.right} y1={y(n * step)} y2={y(n * step)} />
                <text x={PAD.left - 8} y={y(n * step) + 4} textAnchor="end">{count(n * step)}</text>
              </g>
            ))}
            {rows.map((r, i) => (
              <g key={r.date} onPointerEnter={() => setHovered(i)}>
                <rect x={x(i) - slot / 2} y={PAD.top} width={slot} height={HEIGHT - PAD.top} fill="transparent" />
                <rect className={hovered === null || hovered === i ? 'bar' : 'bar faint'} x={x(i) - bar / 2} width={bar} rx={Math.min(4, bar / 4)}
                  y={y(r.target_good)} height={Math.max(0, y(0) - y(r.target_good))} />
                <line className="target" x1={x(i) - bar * 0.7} x2={x(i) + bar * 0.7} y1={y(r.target)} y2={y(r.target)} />
                {i % every === 0 && <text x={x(i)} y={HEIGHT - 8} textAnchor="middle">{UNITS[unit].short(r.date)}</text>}
              </g>
            ))}
          </svg>
        )}
        {chosen && (
          <div className="tip" style={{ top: 0, left: Math.min(Math.max(0, x(hovered) + (hovered < rows.length / 2 ? bar : -bar - 170)), Math.max(0, width - 170)) }}>
            <strong>{percent(chosen.attainment)}</strong> of target<br />{UNITS[unit].long(chosen.date)}
            <div className="muted">Good parts {count(chosen.target_good)}<br />Target {count(chosen.target)}</div>
          </div>
        )}
      </div>
    </div>
  )
}
