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
    else detail = [machine.reason || (machine.state === 'breakdown' && 'No reason given'), time].filter(Boolean).join(', ')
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

const LINE = '#338ced'
const TARGET = '#ffffff'

/** Good and rejected parts in each hour of the shift, with a mark at the hour's target. */
function Hourly({ props, machine, live, w, h }) {
  const hours = (machine && machine.hourly) || []
  const slots = live.shift ? Math.max(1, Math.ceil((Date.parse(live.shift.end) - Date.parse(live.shift.start)) / 3600000)) : 1
  const most = Math.max(1, ...hours.map((x) => Math.max(x.total, x.target || 0)))
  const slot = (w * 0.94) / slots
  const size = Math.min(h * 0.1, slot * 0.3)
  const title = Math.min(h * 0.12, w * 0.05)
  const plot = h * 0.92 - title * 1.4 - size * 3
  const foot = h * 0.04 + size * 1.4 // the clock times
  const key = title * 0.6
  const keys = [['Good', LINE], ['Rejected', COLOURS.red]].concat(hours.some((x) => x.target) ? [['Target', TARGET]] : [])
  return (
    <div className="led-tile" style={{ padding: `${h * 0.04}px ${w * 0.03}px` }}>
      <div className="led-muted led-row" style={{ fontSize: title, lineHeight: 1.4 }}>
        <span style={{ float: 'right', fontSize: title * 0.75, lineHeight: `${title * 1.4}px` }}>
          {keys.map(([name, colour]) => (
            <span key={name} style={{ marginLeft: key }}>
              <i className="led-key" style={{ background: colour, width: key, height: name === 'Target' ? 3 : key, verticalAlign: name === 'Target' ? 'middle' : undefined }} /> {name}
            </span>
          ))}
        </span>
        {props.label}
      </div>
      {!live.shift && <div style={{ fontSize: title }}>No shift now</div>}
      {hours.map((x, i) => (
        <div key={x.start} style={{ position: 'absolute', bottom: h * 0.04, left: w * 0.03 + i * slot, width: slot,
          textAlign: 'center', fontSize: size, lineHeight: 1.4 }}>
          <div>{x.availability == null && !x.total ? '–' : count(x.total)}</div>
          {x.rejected > 0 && <div style={{ height: Math.max(2, (x.rejected / most) * plot), width: '64%', margin: '0 auto 2px', background: COLOURS.red, borderRadius: '4px 4px 0 0' }} />}
          <div style={{ height: (x.good / most) * plot, width: '64%', margin: '0 auto', background: LINE, borderRadius: x.rejected ? 0 : '4px 4px 0 0' }} />
          <div className="led-muted">{plantClock(x.start)}</div>
        </div>
      ))}
      {hours.map((x, i) => x.target > 0 && (
        <div key={x.start} style={{ position: 'absolute', left: w * 0.03 + (i + 0.08) * slot, width: slot * 0.84, height: 3,
          bottom: foot + (x.target / most) * plot - 1, background: TARGET }} />
      ))}
    </div>
  )
}

/** Good parts against the plan. The mark on the bar is where the line should be now. */
function Target({ props, machine, w, h }) {
  const { good, target, expected, ahead } = machine || {}
  const planned = target != null
  const main = count(good)
  const rest = planned ? ` / ${count(target)}` : ''
  const label = Math.min(h * 0.145, w * 0.07)
  const pad = w * 0.04
  const note = !planned ? 'No target for this shift' : ahead === 0 ? 'On target'
    : `${ahead < 0 ? '▼' : '▲'} ${count(Math.abs(ahead))} ${ahead < 0 ? 'behind' : 'ahead'}`
  const place = (value) => `${Math.min(1, Math.max(0, value / target)) * 100}%`
  return (
    <div className="led-tile" style={{ padding: `${h * 0.05}px ${pad}px` }}>
      <div className="led-muted led-row" style={{ fontSize: label, lineHeight: 1.3 }}>{props.label}</div>
      <div style={{ fontSize: fit((main + rest).padEnd(9), w * 0.92, h * 0.34), lineHeight: `${h * 0.37}px`, fontWeight: 700, whiteSpace: 'nowrap' }}>
        {main}<span className="led-muted">{rest}</span>
      </div>
      {planned && (
        <div style={{ position: 'relative', height: h * 0.09, margin: `${h * 0.02}px 0` }}>
          <div className="led-track" style={{ height: '100%' }}><div style={{ height: '100%', width: place(good), background: LINE }} /></div>
          <div style={{ position: 'absolute', top: -h * 0.02, bottom: -h * 0.02, left: place(expected), width: 4, marginLeft: -2, background: TARGET }} />
        </div>
      )}
      <div className={planned ? 'led-row' : 'led-row led-muted'} style={{ fontSize: label, lineHeight: 1.3 }}>{note}</div>
    </div>
  )
}

function RunningPart({ props, machine, w, h }) {
  const text = (machine && machine.part) || ''
  return <div className={`led-line${right(props)}`} style={{ fontSize: sized(props, fit(text, w, h * 0.5)) }}>{text}</div>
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

/** One figure for each hour of the shift. An hour without a value leaves a gap. */
function LineGraph({ props, machine, live, w, h }) {
  const ratio = RATIOS.includes(props.field)
  const slots = live.shift ? Math.max(1, Math.ceil((Date.parse(live.shift.end) - Date.parse(live.shift.start)) / 3600000)) : 1
  const points = ((machine && machine.hourly) || []).map((x, i) => ({ i, start: x.start,
    // No parts in an hour without data means nobody knows, not zero.
    value: x.availability == null && !x.total ? null : x[props.field] }))
  const known = points.filter((p) => p.value != null)
  // Targets are for good parts, so only that line can be compared with them.
  const goals = props.field === 'good' ? ((machine && machine.hourly) || []).map((x, i) => ({ i, value: x.target })).filter((p) => p.value != null) : []
  const top = Math.max(ratio ? 1 : 4, ...known.map((p) => p.value), ...goals.map((p) => p.value))
  const title = Math.min(h * 0.12, w * 0.05)
  const size = Math.max(8, Math.min(h * 0.09, w * 0.03))
  const left = w * 0.03 + size * 3.4
  const slot = (w * 0.97 - left) / slots
  const y0 = title * 1.6 + size * 1.6
  const y1 = h - size * 2.1
  const x = (i) => left + (i + 0.5) * slot
  const y = (value) => y1 - (value / top) * (y1 - y0)
  const text = (value) => (ratio ? percent(value, 0) : count(Math.round(value)))
  const path = known.map((p, n) => `${n && known[n - 1].i === p.i - 1 ? 'L' : 'M'}${x(p.i)},${y(p.value)}`).join('')
  const colour = props.colour || LINE
  const every = Math.max(1, Math.ceil((size * 3.4) / slot)) // leave out labels that would touch
  const last = known.length ? known[known.length - 1].i : 0
  const dot = Math.max(4, size * 0.3)
  return (
    <div className="led-tile">
      <div className="led-muted led-title" style={{ fontSize: title, left: w * 0.03, top: h * 0.03 }}>{props.label}</div>
      {!known.length && <div className="led-title" style={{ fontSize: title, left: w * 0.03, top: h * 0.45 }}>{live.shift ? 'No figures yet' : 'No shift now'}</div>}
      {known.length > 0 && (
        <svg width={w} height={h} style={{ position: 'absolute', top: 0, left: 0, fontSize: size }}>
          {[0, 0.5, 1].map((part) => (
            <g key={part}>
              <line x1={left} x2={w * 0.97} y1={y(part * top)} y2={y(part * top)} stroke="#4a4a4a" strokeWidth="1" />
              <text className="led-label" x={left - size * 0.5} y={y(part * top) + size * 0.35} textAnchor="end">{text(part * top)}</text>
            </g>
          ))}
          {points.map((p) => p.i % every === 0 && <text key={p.i} className="led-label" x={x(p.i)} y={h - size * 0.6} textAnchor="middle">{plantClock(p.start)}</text>)}
          {goals.length > 0 && <path d={goals.map((p, n) => `${n ? 'L' : 'M'}${x(p.i)},${y(p.value)}`).join('')} fill="none" stroke={TARGET} strokeWidth="2" strokeDasharray="8 6" />}
          {goals.length > 0 && <text className="led-label" x={w * 0.97} y={title * 1.2} textAnchor="end">- - Target</text>}
          <path d={path} fill="none" stroke={colour} strokeWidth={Math.max(2, size * 0.14)} strokeLinejoin="round" />
          {known.map((p) => <circle key={p.i} cx={x(p.i)} cy={y(p.value)} r={dot} fill={colour} />)}
          {known.map((p) => (last - p.i) % every === 0 && (
            <text key={p.i} x={x(p.i)} y={y(p.value) - dot - size * 0.4} textAnchor="middle" fill="currentColor" fontWeight="700">{text(p.value)}</text>
          ))}
        </svg>
      )}
    </div>
  )
}

const SLICES = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b']
const REST = '#8a8a8a'
const MOST_SLICES = SLICES.length

/** Parts of a pie as { name, amount, colour, text }. Empty parts are left out. */
function pieParts(kind, machine) {
  if (!machine) return []
  if (kind === 'time') {
    return ['running', 'idle', 'stopped', 'breakdown', 'shutdown', 'no_data'].map((state) => {
      const amount = machine[state === 'running' ? 'run_sec' : `${state}_sec`]
      return { name: STATES[state].label, amount, text: duration(amount), colour: state === 'no_data' ? '#4a4a4a' : STATES[state].colour }
    }).filter((p) => p.amount > 0)
  }
  if (kind === 'parts') {
    return [['Good', machine.good, COLOURS.green], ['Rejected', machine.rejected, COLOURS.red]]
      .map(([name, amount, colour]) => ({ name, amount, colour, text: count(amount) })).filter((p) => p.amount > 0)
  }
  const text = (amount) => (kind === 'reject' ? count(amount) : duration(amount))
  const all = machine[`${kind}_reasons`]
  // In order of name, so a reason keeps its place and colour while the amounts change.
  const shown = all.slice(0, all.length > MOST_SLICES ? MOST_SLICES - 1 : MOST_SLICES)
    .sort((a, b) => (a.reason < b.reason ? -1 : 1))
    .map((r, i) => ({ name: r.reason, amount: r.amount, colour: SLICES[i], text: text(r.amount) }))
  const rest = all.slice(shown.length).reduce((sum, r) => sum + r.amount, 0)
  return rest > 0 ? [...shown, { name: 'Other', amount: rest, colour: REST, text: text(rest) }] : shown
}

function PieChart({ props, machine, w, h }) {
  const parts = pieParts(props.kind, machine)
  const total = parts.reduce((sum, p) => sum + p.amount, 0)
  const title = Math.min(h * 0.12, w * 0.07)
  const top = title * 1.7
  const beside = w > (h - top) * 1.25 // the legend goes beside a wide pie and below a tall one
  const across = beside ? Math.min(h - top - h * 0.05, w * 0.45) : Math.min(w * 0.8, (h - top) * 0.55)
  const r = Math.max(1, across / 2)
  const legendW = beside ? w * 0.92 - across - w * 0.04 : w * 0.92
  const legendH = beside ? h - top - h * 0.05 : h - top - across - h * 0.06
  const row = Math.min(legendH / Math.max(1, parts.length), legendW * 0.13, h * 0.14)
  const edge = (props.style && props.style.background) || '#1c1c1c'
  let turn = 0
  const slices = parts.map((p) => {
    const from = turn
    turn += (p.amount / total) * 2 * Math.PI
    const point = (angle) => `${r + r * Math.sin(angle)},${r - r * Math.cos(angle)}`
    return { ...p, d: `M${r},${r}L${point(from)}A${r},${r} 0 ${turn - from > Math.PI ? 1 : 0} 1 ${point(turn)}Z` }
  })
  return (
    <div className="led-tile">
      <div className="led-muted led-title" style={{ fontSize: title, left: w * 0.03, top: h * 0.03 }}>{props.label}</div>
      {!parts.length && <div className="led-title" style={{ fontSize: title, left: w * 0.03, top }}>None so far</div>}
      {parts.length > 0 && (
        <svg width={across} height={across} style={{ position: 'absolute', top, left: beside ? w * 0.04 : (w - across) / 2 }}>
          {slices.length === 1 ? <circle cx={r} cy={r} r={r} fill={slices[0].colour} />
            : slices.map((p) => <path key={p.name} d={p.d} fill={p.colour} stroke={edge} strokeWidth="2" />)}
        </svg>
      )}
      <div style={{ position: 'absolute', left: beside ? across + w * 0.08 : w * 0.04, width: legendW, fontSize: row * 0.6, lineHeight: `${row}px`,
        top: beside ? top + Math.max(0, (across - row * parts.length) / 2) : top + across + h * 0.03 }}>
        {parts.map((p) => (
          <div key={p.name} className="led-row">
            <strong>{p.text} <span className="led-muted">{Math.round((p.amount / total) * 100)}%</span></strong>
            <i className="led-key" style={{ background: p.colour, width: row * 0.45, height: row * 0.45 }} /> {p.name}
          </div>
        ))}
      </div>
    </div>
  )
}

export const WIDGETS = {
  name: Name, text: Text, clock: Clock, shift: Shift, status: Status, value: Value, meter: Meter,
  reasons: Reasons, timeline: Timeline, hourly: Hourly, line: LineGraph, pie: PieChart, breakdowns: Breakdowns, tag: PlcValue, image: Picture,
  target: Target, part: RunningPart,
}
