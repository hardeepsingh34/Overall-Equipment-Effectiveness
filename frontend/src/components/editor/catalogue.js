const COLUMNS = 96 // steps across the screen while editing
const SIZE_COLUMNS = 24 // the first sizes below are for a screen this many steps wide
const SMALLEST = 2

/** Every component the admin can add: its first size, first settings, and what can be changed. */
const OEE_COLOURS = { limits: [[0.6, 'red'], [0.85, 'yellow']], above: 'green' }

export const CATALOGUE = {
  status: { label: 'Machine status', size: [8, 3], props: {}, options: ['machine'], style: ['size', 'align', 'border'] },
  value: { label: 'Number', size: [6, 3], props: { field: 'total', label: 'Total' }, options: ['machine', 'field', 'label', 'colours'], style: ['size', 'align', 'text', 'background', 'border'] },
  target: { label: 'Target and actual', size: [10, 4], props: { label: 'Target and good parts' }, options: ['machine', 'label'], style: ['text', 'background', 'border'] },
  part: { label: 'Running part', size: [6, 2], props: {}, options: ['machine'], style: ['size', 'align', 'text', 'background', 'border'] },
  meter: { label: 'Progress bar', size: [8, 2], props: { field: 'oee', label: 'OEE', colours: OEE_COLOURS }, options: ['machine', 'ratio', 'label', 'colours'], style: ['text', 'background', 'border'] },
  tag: { label: 'PLC value', size: [6, 3], props: { label: 'PLC value', address: '', data_type: 'REAL', decimals: 1 }, options: ['machine', 'label', 'address', 'colours'], style: ['size', 'align', 'text', 'background', 'border'] },
  line: { label: 'Line graph', size: [12, 5], props: { field: 'oee', label: 'OEE by hour' }, options: ['machine', 'hourly', 'label', 'line'], style: ['text', 'background', 'border'] },
  pie: { label: 'Pie chart', size: [10, 5], props: { kind: 'time', label: 'Time this shift' }, options: ['machine', 'pie', 'label'], style: ['text', 'background', 'border'] },
  hourly: { label: 'Parts per hour', size: [12, 4], props: { label: 'Parts per hour' }, options: ['machine', 'label'], style: ['text', 'background', 'border'] },
  reasons: { label: 'Top reasons', size: [10, 4], props: { kind: 'reject', label: 'Reject reasons' }, options: ['machine', 'reasons', 'label'], style: ['text', 'background', 'border'] },
  breakdowns: { label: 'Recent breakdowns', size: [10, 4], props: { label: 'Recent breakdowns' }, options: ['machine', 'label'], style: ['text', 'background', 'border'] },
  timeline: { label: 'Shift timeline', size: [24, 2], props: {}, options: ['machine'], style: ['text', 'background', 'border'] },
  name: { label: 'Machine name', size: [8, 2], props: {}, options: ['machine'], style: ['size', 'align', 'text', 'background', 'border'] },
  text: { label: 'Text', size: [8, 2], props: { text: 'Text' }, options: ['text'], style: ['size', 'align', 'text', 'background', 'border'] },
  image: { label: 'Picture', size: [4, 2], props: {}, options: ['image'], style: ['background', 'border'] },
  shift: { label: 'Shift', size: [7, 2], props: {}, options: [], style: ['size', 'align', 'text', 'background', 'border'] },
  clock: { label: 'Clock', size: [5, 2], props: {}, options: [], style: ['size', 'align', 'text', 'background', 'border'] },
}

export const RATIOS = [['oee', 'OEE'], ['availability', 'Availability'], ['performance', 'Performance'], ['quality', 'Quality']]
const PARTS = [['total', 'Total'], ['good', 'Good'], ['rejected', 'Rejected']]
export const HOURLY = [...RATIOS, ...PARTS].map(([name, text]) => [name, `${text} by hour`])
export const REASONS = [['reject', 'Reject reasons'], ['breakdown', 'Breakdown reasons'], ['loss', 'All losses'], ['category', 'Losses by category']]
export const PIES = [['time', 'Time this shift'], ['parts', 'Good and rejected parts'], ...REASONS]
export const FIGURES = [...RATIOS, ...PARTS,
  ['target', 'Target this shift'], ['expected', 'Target up to now'], ['ahead', 'Ahead or behind'],
  ['run_sec', 'Running time'], ['idle_sec', 'Idle time'], ['stopped_sec', 'Stopped time'], ['breakdown_sec', 'Breakdown time'],
  ['shutdown_sec', 'Shutdown time'], ['no_data_sec', 'No data time']]
export const isRatio = (field) => RATIOS.some(([name]) => name === field)

const overlaps = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h

/** The same design on a finer grid, so components can be moved and resized in small steps. */
export function refined(layout) {
  const factor = Math.floor(COLUMNS / layout.columns)
  if (factor <= 1) return layout
  return {
    columns: layout.columns * factor,
    rows: layout.rows * factor,
    components: layout.components.map((c) => ({ ...c, x: c.x * factor, y: c.y * factor, w: c.w * factor, h: c.h * factor })),
  }
}

/** A new component in the first free space, or at the top left if the screen is full. */
export function place(layout, type, props = CATALOGUE[type].props, size = undefined) {
  const wanted = size ?? CATALOGUE[type].size.map((n) => Math.round((n * layout.columns) / SIZE_COLUMNS))
  const [w, h] = [Math.min(wanted[0], layout.columns), Math.min(wanted[1], layout.rows)]
  const next = { id: `c${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`, type, x: 0, y: 0, w, h, props }
  for (let y = 0; y + h <= layout.rows; y += 1) {
    for (let x = 0; x + w <= layout.columns; x += 1) {
      const spot = { ...next, x, y }
      if (!layout.components.some((c) => overlaps(c, spot))) return spot
    }
  }
  return next
}

const clamp = (value, low, high) => Math.min(high, Math.max(low, value))

export function moved(c, dx, dy, layout) {
  return { ...c, x: clamp(c.x + dx, 0, layout.columns - c.w), y: clamp(c.y + dy, 0, layout.rows - c.h) }
}

/** Pull one or two sides. edge is made of n, s, e and w, and the opposite sides stay where they are. */
export function resized(c, dx, dy, layout, edge = 'se') {
  const next = { ...c }
  const [minW, minH] = [Math.min(SMALLEST, c.w), Math.min(SMALLEST, c.h)]
  if (edge.includes('e')) next.w = clamp(c.w + dx, minW, layout.columns - c.x)
  if (edge.includes('s')) next.h = clamp(c.h + dy, minH, layout.rows - c.y)
  if (edge.includes('w')) { next.x = clamp(c.x + dx, 0, c.x + c.w - minW); next.w = c.x + c.w - next.x }
  if (edge.includes('n')) { next.y = clamp(c.y + dy, 0, c.y + c.h - minH); next.h = c.y + c.h - next.y }
  return next
}

/** Another screen's layout for this one. Parts showing that screen's machine show this screen's machine. */
export const adapted = (layout, fromPlc) => ({
  ...layout,
  components: layout.components.map((c) => (fromPlc != null && c.props.machine === fromPlc
    ? { ...c, props: { ...c.props, machine: undefined } } : c)),
})
