import { COLOURS } from '../display/widgets.jsx'

const NEW = { limits: [[0, 'red']], above: 'green' }

/** "Below 60% red, below 85% yellow, otherwise green". Ratios are shown as percentages. */
export default function ColourRules({ rules, percent, onChange }) {
  const factor = percent ? 100 : 1
  const hex = (colour) => COLOURS[colour] || colour
  const setLimit = (index, part) => onChange({ ...rules,
    limits: rules.limits.map((limit, i) => (i === index ? [part[0] ?? limit[0], part[1] ?? limit[1]] : limit)) })
  if (!rules) {
    return <button onClick={() => onChange(percent ? { limits: [[0.6, 'red'], [0.85, 'yellow']], above: 'green' } : NEW)}>Add colour rules</button>
  }
  return (
    <fieldset className="shift">
      <legend>Colour rules</legend>
      {rules.limits.map((limit, i) => (
        <div className="row actions left" key={i}>
          <span>Below</span>
          <input type="number" step="any" className="narrow-input" aria-label={`Limit ${i + 1}`} defaultValue={Number((limit[0] * factor).toFixed(6))}
            key={`${i}-${limit[0]}`} onBlur={(e) => {
              const value = Number(e.target.value) / factor
              if (e.target.value !== '' && Math.abs(value - limit[0]) > 1e-9) setLimit(i, [value])
            }} />
          {percent && <span>%</span>}
          <input type="color" aria-label={`Colour ${i + 1}`} value={hex(limit[1])} onChange={(e) => setLimit(i, [undefined, e.target.value])} />
          <button aria-label={`Remove limit ${i + 1}`} onClick={() => onChange({ ...rules, limits: rules.limits.filter((_, n) => n !== i) })}>✕</button>
        </div>
      ))}
      <div className="row actions left">
        <span>Otherwise</span>
        <input type="color" aria-label="Colour otherwise" value={hex(rules.above)} onChange={(e) => onChange({ ...rules, above: e.target.value })} />
      </div>
      <label className="check">
        <input type="checkbox" checked={!!rules.fill} onChange={(e) => onChange({ ...rules, fill: e.target.checked })} />
        Colour the whole component
      </label>
      <div className="row">
        <button disabled={rules.limits.length >= 6}
          onClick={() => onChange({ ...rules, limits: [...rules.limits, [(rules.limits[rules.limits.length - 1]?.[0] ?? 0) + (percent ? 0.05 : 10), 'yellow']] })}>Add limit</button>
        <button onClick={() => onChange(undefined)}>Remove rules</button>
      </div>
    </fieldset>
  )
}
