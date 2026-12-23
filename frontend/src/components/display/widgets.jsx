/**
 * The components an LED screen is made of. Each gets its size in pixels and
 * chooses its own text size, because old browsers cannot scale text to a box.
 */
import { count, duration, percent } from '../../utils/format.js'
import { STATES } from '../../utils/states.js'

export const COLOURS = { red: '#dc3c3d', yellow: '#fbb315', green: '#0aac23' }
const RATIOS = ['oee', 'availability', 'performance', 'quality']

/** Largest text size that fits a box. Letters are about 0.6 as wide as they are tall. */
const fit = (text, width, height) =>
  Math.floor(Math.max(8, Math.min(height, width / (Math.max(1, String(text).length) * 0.6))))

// Times from the server are in plant time, so their clock part is used as it is.
const plantClock = (iso) => iso.slice(11, 16)
function show(field, value) {
  if (RATIOS.includes(field)) return percent(value)
  return field.slice(-4) === '_sec' ? (value == null ? '–' : duration(value)) : count(value)
}

/** The admin can make text smaller than the largest size that fits. */
const sized = (props, size) => size * ((props.style && props.style.size) || 1)
const right = (props) => (props.style && props.style.align ? '' : ' led-right')

function colourFor(rules, value) {
  if (!rules || value == null) return undefined
  const limit = rules.limits.find(([below]) => value < below)
  const colour = limit ? limit[1] : rules.above
  return COLOURS[colour] || colour
}

/** Black or white, whichever is easier to read on a colour. */
function inkOn(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.18 ? '#0b0b0b' : '#ffffff'
}

function Name({ props, machine, w, h }) {
  const text = machine ? machine.name : 'No machine chosen'
  return <div className="led-line" style={{ fontSize: sized(props, fit(text, w, h * 0.7)), fontWeight: 700 }}>{text}</div>
}

function Text({ props, w, h }) {
  const text = props.text || ''
  return <div className="led-line" style={{ fontSize: sized(props, fit(text, w, h * 0.7)), fontWeight: 700 }}>{text}</div>
}

function Clock({ props, live, w, h }) {
  const text = plantClock(live.local_time)
  return <div className={`led-line${right(props)}`} style={{ fontSize: sized(props, fit(text, w, h * 0.7)) }}>{text}</div>
}

function Shift({ props, live, w, h }) {
  const text = live.shift
    ? `${live.shift.name} ${plantClock(live.shift.start)}–${plantClock(live.shift.end)}` : 'No shift now'
  return <div className={`led-line led-muted${right(props)}`} style={{ fontSize: sized(props, fit(text, w, h * 0.4)) }}>{text}</div>
}

function Status({ props, machine, live, w, h }) {
  const state = STATES[machine ? machine.state : 'no_data']
  const label = `${state.icon} ${state.label}`
  let detail = 'Choose a machine on the Screens page'
  if (machine) {
    const time = machine.since ? duration((Date.parse(live.time) - Date.parse(machine.since)) / 1000) : ''
    if (machine.state === 'no_data') detail = machine.error || (time ? `Last read ${time} ago` : 'Not read yet')
    else detail = [machine.state === 'breakdown' && (machine.reason || 'No reason given'), time].filter(Boolean).join(', ')
  }
  // Long details use two lines, so they stay readable from a distance.
  const single = fit(detail, w * 0.92, h * 0.24)
  const wraps = single < h * 0.16
  return (
    <div className="led-fill" style={{ background: state.colour, color: state.ink }}>
      <div className="led-middle">
        <div style={{ fontSize: sized(props, fit(label, w * 0.92, h * 0.5)), fontWeight: 700, lineHeight: 1.15 }}>{label}</div>
        <div style={{ fontSize: wraps ? Math.min(h * 0.16, fit(detail, w * 1.7, h)) : single, lineHeight: 1.2,
          whiteSpace: wraps ? 'normal' : 'nowrap' }}>{detail}</div>
      </div>
    </div>
  )
}

function Tile({ label, text, room, colour, props, w, h }) {
  const fill = colour && props.colours.fill
  const style = fill ? { background: colour, color: inkOn(colour) }
    : colour && { borderLeft: `${Math.max(6, Math.round(w * 0.025))}px solid ${colour}` }
  return (
    <div className="led-tile" style={style || undefined}>
      <div className="led-middle">
        {label && <div className={fill ? '' : 'led-muted'} style={{ fontSize: sized(props, fit(label, w * 0.8, h * 0.2)) }}>{label}</div>}
        <div style={{ fontSize: sized(props, fit(text.padEnd(room), w * 0.86, h * (label ? 0.62 : 0.8))), fontWeight: 700, lineHeight: 1.1,
          whiteSpace: 'nowrap' }}>{text}</div>
      </div>
    </div>
  )
}

function Value({ props, machine, w, h }) {
  const value = machine && machine[props.field]
  return <Tile props={props} w={w} h={h} label={props.label} text={show(props.field, value)}
    room={RATIOS.includes(props.field) ? 6 : 4} colour={colourFor(props.colours, value)} />
}

/** A value read straight from an address in the PLC. */
function PlcValue({ props, machine, w, h }) {
  const raw = machine && props.address ? machine.tags[`${props.address}|${props.data_type}`] : undefined
  let text
  let value
  if (!props.address) text = 'No address'
  else if (raw === null) text = `Cannot read ${props.address}`
  else if (raw === undefined) text = '–'
  else if (typeof raw === 'boolean') text = raw ? (props.on || 'On') : (props.off || 'Off')
  else {
    value = raw * (props.scale == null ? 1 : props.scale) + (props.offset || 0)
    const digits = props.decimals == null ? 0 : props.decimals
    text = value.toLocaleString('en-GB', { minimumFractionDigits: digits, maximumFractionDigits: digits })
    if (props.unit) text += ` ${props.unit}`
  }
  if (typeof raw === 'boolean') value = raw ? 1 : 0
  return <Tile props={props} w={w} h={h} label={props.label} text={text} room={4} colour={colourFor(props.colours, value)} />
}

function Picture({ props }) {
  if (!props.image) return <div className="led-muted">No picture chosen</div>
  return <div className="led-full" style={{ background: `url(/api/images/${props.image}) center / contain no-repeat` }} />
}

function Meter({ props, machine, w, h }) {
  const value = machine && machine[props.field]
  const text = percent(value)
  // Room for the longest label, so meters side by side have the same text size.
  const size = Math.min(h * 0.4, fit('Availability 100.0%', w * 0.92, h))
  return (
    <div className="led-tile" style={{ padding: `${h * 0.12}px ${w * 0.03}px` }}>
      <div style={{ fontSize: size, lineHeight: 1.35, overflow: 'hidden' }}>
        <span className="led-muted">{props.label}</span>
        <strong style={{ float: 'right' }}>{text}</strong>
      </div>
      <div className="led-track" style={{ height: h * 0.18, marginTop: h * 0.03 }}>
        <div style={{ height: '100%', width: `${Math.min(1, value || 0) * 100}%`, background: colourFor(props.colours, value) || '#338ced' }} />
      </div>
    </div>
  )
}

function Reasons({ props, machine, w, h }) {
  const items = (machine && machine[`${props.kind}_reasons`]) || []
  const row = Math.min(h / 5, w * 0.085)
  const shown = items.slice(0, Math.max(1, Math.floor((h * 0.94 - row) / row)))
  return (
    <div className="led-tile" style={{ padding: `${h * 0.03}px ${w * 0.03}px`, fontSize: row * 0.62, lineHeight: `${row}px` }}>
      <div className="led-muted">{props.label}</div>
      {!shown.length && <div>None so far</div>}
      {shown.map((r) => (
        <div key={r.reason} className="led-row">
          <strong>{props.kind === 'reject' ? count(r.amount) : duration(r.amount)}</strong>
          <span>{r.reason}</span>
        </div>
      ))}
    </div>
  )
}

function Timeline({ machine, live, w, h }) {
  const parts = (machine && machine.timeline) || []
  const present = Object.keys(STATES).filter((s) => parts.some((p) => p[0] === s))
  const size = Math.min(h * 0.24, w * 0.02)
  return (
    <div className="led-full">
      <div className="led-track" style={{ height: h * 0.5, position: 'relative' }}>
        {parts.map(([state, from, to]) => (
          <div key={from} style={{ position: 'absolute', top: 0, bottom: 0, left: `${from * 100}%`,
            width: `${(to - from) * 100}%`, background: STATES[state].colour }} />
        ))}
      </div>
      <div className="led-muted" style={{ fontSize: size, lineHeight: 1.6, textAlign: 'center' }}>
        <span style={{ float: 'left' }}>{live.shift && plantClock(live.shift.start)}</span>
        <span style={{ float: 'right' }}>{live.shift && plantClock(live.shift.end)}</span>
        {present.map((s) => (
          <span key={s} style={{ marginRight: size }}>
            <i className="led-key" style={{ background: STATES[s].colour, width: size * 0.8, height: size * 0.8 }} /> {STATES[s].label}
          </span>
        ))}
      </div>
    </div>
  )
}

/** Parts made in each hour of the shift. */
function Hourly({ props, machine, live, w, h }) {
  const hours = (machine && machine.hourly) || []
  const slots = live.shift ? Math.max(1, Math.ceil((Date.parse(live.shift.end) - Date.parse(live.shift.start)) / 3600000)) : 1
  const most = Math.max(1, ...hours.map((x) => x.total))
  const slot = (w * 0.94) / slots
  const size = Math.min(h * 0.1, slot * 0.3)
  const title = Math.min(h * 0.12, w * 0.05)
  const plot = h * 0.92 - title * 1.4 - size * 3
  return (
    <div className="led-tile" style={{ padding: `${h * 0.04}px ${w * 0.03}px` }}>
      <div className="led-muted" style={{ fontSize: title, lineHeight: 1.4 }}>{props.label}</div>
      {!live.shift && <div style={{ fontSize: title }}>No shift now</div>}
      {hours.map((x, i) => (
        <div key={x.start} style={{ position: 'absolute', bottom: h * 0.04, left: w * 0.03 + i * slot, width: slot,
          textAlign: 'center', fontSize: size, lineHeight: 1.4 }}>
          <div>{count(x.total)}</div>
          <div style={{ height: (x.total / most) * plot, width: '64%', margin: '0 auto', background: '#338ced', borderRadius: '4px 4px 0 0' }} />
          <div className="led-muted">{plantClock(x.start)}</div>
        </div>
      ))}
    </div>
  )
}

function Breakdowns({ props, machine, w, h }) {
  const items = (machine && machine.recent_breakdowns) || []
  const row = Math.min(h / 5, w * 0.085)
  const shown = items.slice(0, Math.max(1, Math.floor((h * 0.94 - row) / row)))
  return (
    <div className="led-tile" style={{ padding: `${h * 0.03}px ${w * 0.03}px`, fontSize: row * 0.62, lineHeight: `${row}px` }}>
      <div className="led-muted">{props.label}</div>
      {!shown.length && <div>None so far</div>}
      {shown.map((b) => (
        <div key={b.start} className="led-row">
          <strong>{duration(b.seconds)}{b.ongoing ? ' so far' : ''}</strong>
          <span className="led-muted">{plantClock(b.start)} </span><span>{b.reason || 'No reason given'}</span>
        </div>
      ))}
    </div>
  )
}

export const WIDGETS = {
  name: Name, text: Text, clock: Clock, shift: Shift, status: Status, value: Value, meter: Meter,
  reasons: Reasons, timeline: Timeline, hourly: Hourly, breakdowns: Breakdowns, tag: PlcValue, image: Picture,
}
