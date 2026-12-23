import { useEffect, useRef, useState } from 'react'
import Screen, { boxOf } from '../display/Screen.jsx'
import { CATALOGUE, moved, resized } from './catalogue.js'

const EDGES = ['n', 's', 'w', 'e', 'nw', 'ne', 'sw', 'se']
const KEYS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }

/** The screen with live values, and a handle on every component to move and resize it. */
export default function Canvas({ layout, plcId, live, shape, selected, onSelect, onChange, onRemove }) {
  const holder = useRef(null)
  const [width, setWidth] = useState(0)
  const [drag, setDrag] = useState(null) // { id, edge, startX, startY, next }

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width))
    observer.observe(holder.current)
    return () => observer.disconnect()
  }, [])

  // Tall screens are drawn narrower, so the whole screen stays visible.
  const drawn = Math.min(width, 760 * shape)
  const height = drawn / shape
  const shown = drag
    ? { ...layout, components: layout.components.map((c) => (c.id === drag.id ? drag.next : c)) } : layout

  const start = (event, c, edge) => {
    if (event.button !== 0) return
    event.stopPropagation()
    event.currentTarget.setPointerCapture(event.pointerId)
    onSelect(c.id)
    setDrag({ id: c.id, edge, startX: event.clientX, startY: event.clientY, next: c })
  }
  const move = (event) => {
    if (!drag) return
    const c = layout.components.find((x) => x.id === drag.id)
    if (!c) return
    const dx = Math.round((event.clientX - drag.startX) / (drawn / layout.columns))
    const dy = Math.round((event.clientY - drag.startY) / (height / layout.rows))
    setDrag({ ...drag, next: drag.edge ? resized(c, dx, dy, layout, drag.edge) : moved(c, dx, dy, layout) })
  }
  const chosen = shown.components.find((c) => c.id === selected)
  const stop = () => {
    if (!drag) return
    const before = layout.components.find((x) => x.id === drag.id)
    const { next } = drag
    if (before && (before.x !== next.x || before.y !== next.y || before.w !== next.w || before.h !== next.h)) onChange(next)
    setDrag(null)
  }
  const key = (event, c) => {
    if (event.key === 'Delete' || event.key === 'Backspace') { event.preventDefault(); onRemove(c.id); return }
    const step = KEYS[event.key]
    if (!step) return
    event.preventDefault()
    onChange((event.shiftKey ? resized : moved)(c, step[0], step[1], layout), `keys-${c.id}`)
  }

  return (
    <div className="canvas-holder" ref={holder}>
      {width > 0 && (
        <div className="canvas" style={{ width: drawn, height }} onPointerDown={() => onSelect(null)}>
          <Screen layout={shown} plcId={plcId} live={live} width={drawn} height={height} />
          {shown.components.map((c) => (
            <div key={c.id} role="button" tabIndex={0} aria-pressed={c.id === selected}
              aria-label={`${CATALOGUE[c.type].label}, column ${c.x + 1}, row ${c.y + 1}, ${c.w} by ${c.h}`}
              className={`handle${c.id === selected ? ' chosen' : ''}`} style={boxOf(c, layout, drawn, height)}
              onFocus={() => onSelect(c.id)} onKeyDown={(e) => key(e, c)}
              onPointerDown={(e) => start(e, c, null)} onPointerMove={move} onPointerUp={stop} onPointerCancel={() => setDrag(null)} />
          ))}
          {/* Drawn last, so other components never cover the grips. */}
          {chosen && (
            <div className="grips" style={boxOf(chosen, layout, drawn, height)}>
              {EDGES.map((edge) => (
                <span key={edge} className={`grip ${edge}`} onPointerDown={(e) => start(e, chosen, edge)}
                  onPointerMove={move} onPointerUp={stop} onPointerCancel={() => setDrag(null)} />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
