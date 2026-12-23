import { useEffect, useRef, useState } from 'react'
import { day, percent } from '../../utils/format.js'

const HEIGHT = 240
const PAD = { left: 44, right: 28, top: 12, bottom: 28 }
const DAY = 86400000
const short = (iso) => new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' })

/** OEE for each day. Days without a shift leave a gap in the line. */
export default function OeeTrend({ days }) {
  const holder = useRef(null)
  const [width, setWidth] = useState(0)
  const [hovered, setHovered] = useState(null)
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width))
    observer.observe(holder.current)
    return () => observer.disconnect()
  }, [])

  const points = days.filter((d) => d.oee != null).map((d) => ({ ...d, at: Date.parse(d.date) }))
  const first = points[0]?.at
  const span = Math.max(DAY, (points[points.length - 1]?.at ?? 0) - first)
  const top = Math.max(1, ...points.map((p) => p.oee))
  const x = (at) => (points.length === 1 ? (PAD.left + width - PAD.right) / 2
    : PAD.left + ((at - first) / span) * (width - PAD.left - PAD.right))
  const y = (value) => PAD.top + (1 - value / top) * (HEIGHT - PAD.top - PAD.bottom)
  const line = points.map((p, i) => `${i && p.at - points[i - 1].at === DAY ? 'L' : 'M'}${x(p.at)},${y(p.oee)}`).join('')
  const every = Math.max(1, Math.ceil(points.length / Math.max(1, Math.floor(width / 90))))
  const nearest = (clientX) => {
    const at = clientX - holder.current.getBoundingClientRect().left
    return points.reduce((best, p, i) => (Math.abs(x(p.at) - at) < Math.abs(x(points[best].at) - at) ? i : best), 0)
  }
  const chosen = points[hovered]

  return (
    <div className="trend" ref={holder}>
      {width > 0 && points.length > 0 && (
        <svg width={width} height={HEIGHT} role="img" aria-label="OEE for each day. The same figures are in the table of days."
          onPointerMove={(e) => setHovered(nearest(e.clientX))} onPointerLeave={() => setHovered(null)}>
          {[0, 0.25, 0.5, 0.75, 1].map((v) => (
            <g key={v}>
              <line className="grid" x1={PAD.left} x2={width - PAD.right} y1={y(v)} y2={y(v)} />
              <text x={PAD.left - 8} y={y(v) + 4} textAnchor="end">{v * 100}%</text>
            </g>
          ))}
          {points.map((p, i) => i % every === 0 && <text key={p.date} x={x(p.at)} y={HEIGHT - 8} textAnchor="middle">{short(p.date)}</text>)}
          {chosen && <line className="cross" x1={x(chosen.at)} x2={x(chosen.at)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />}
          <path d={line} />
          {(points.length <= 40 ? points : points.filter((p) => p === chosen)).map((p) => <circle key={p.date} cx={x(p.at)} cy={y(p.oee)} r={p === chosen ? 6 : 4} />)}
        </svg>
      )}
      {chosen && (
        <div className="tip" style={{ top: chosen.oee / top > 0.5 ? y(chosen.oee) + 14 : 0, left: Math.min(Math.max(0, x(chosen.at) - 85), Math.max(0, width - 170)) }}>
          <strong>{percent(chosen.oee)}</strong> OEE<br />{day(chosen.date)}<br />
          <span className="muted">Availability {percent(chosen.availability)}<br />Performance {percent(chosen.performance)}<br />Quality {percent(chosen.quality)}</span>
        </div>
      )}
    </div>
  )
}
