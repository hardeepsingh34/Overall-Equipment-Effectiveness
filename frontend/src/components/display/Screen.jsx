import { Component } from 'react'
import { WIDGETS } from './widgets.jsx'

/** Keeps one faulty component from blanking the whole screen. */
class Guard extends Component {
  state = { failed: false }

  static getDerivedStateFromError() { return { failed: true } }

  render() {
    return this.state.failed ? <div className="led-muted">This component has a problem</div> : this.props.children
  }
}

/** Position of a component in pixels. The editor uses it too, so its handles always line up. */
export function boxOf(c, layout, width, height) {
  const cellW = width / layout.columns
  const cellH = height / layout.rows
  const gap = Math.max(1, Math.round(Math.min(width, height) * 0.006))
  return { left: c.x * cellW + gap, top: c.y * cellH + gap, width: c.w * cellW - 2 * gap, height: c.h * cellH - 2 * gap }
}

/** The admin's colours. Variables let them reach the tile and label inside. */
function look({ text, background, border, align } = {}) {
  const style = {}
  if (text) { style.color = text; style['--led-muted'] = text }
  if (background) { style.background = background; style['--led-tile'] = 'transparent' }
  if (background || border) style['--led-pad'] = '2%'
  if (border) style.border = `2px solid ${border}`
  if (align) style.textAlign = align
  return style
}

/** Draws a layout at the given size in pixels. */
export default function Screen({ layout, plcId, live, width, height }) {
  return (
    <div className="led-screen" style={{ width, height }}>
      {layout.components.map((c) => {
        const Widget = WIDGETS[c.type]
        if (!Widget) return null
        const id = c.props.machine == null ? plcId : c.props.machine
        const box = boxOf(c, layout, width, height)
        const edge = c.props.style && c.props.style.border ? 4 : 0
        return (
          <div key={c.id} className="led-box" style={{ ...look(c.props.style), ...box }}>
            <Guard key={JSON.stringify(c.props)}>
              <Widget props={c.props} live={live} machine={live.machines.find((m) => m.id === id)}
                w={Math.max(1, box.width - edge)} h={Math.max(1, box.height - edge)} />
            </Guard>
          </div>
        )
      })}
    </div>
  )
}
