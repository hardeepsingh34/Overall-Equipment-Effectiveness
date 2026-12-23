import { UNITS } from '../../utils/period.js'

/** Buttons to choose one of a few options. options: [[value, label]] */
export function Choice({ label, options, value, onChange }) {
  return (
    <div className="row" role="group" aria-label={label}>
      {options.map(([name, text]) => <button key={name} aria-pressed={value === name} onClick={() => onChange(name)}>{text}</button>)}
    </div>
  )
}

const LISTS = { day: 'days', week: 'weeks', month: 'months' }
export const periodsOf = (report, unit) => report[LISTS[unit]]

/** Day, week or month, for a report that is long enough to have more than one of them. */
export function UnitChoice({ report, value, onChange }) {
  const units = Object.keys(UNITS).filter((unit) => unit === 'day' || periodsOf(report, unit).length > 1)
  return units.length > 1 && <Choice label="Show by" options={units.map((u) => [u, UNITS[u].label])} value={value} onChange={onChange} />
}
