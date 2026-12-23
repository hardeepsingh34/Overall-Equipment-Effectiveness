import Field from '../common/Field.jsx'

const FIELDS = [['w', 'Width', 'columns', 'x'], ['h', 'Height', 'rows', 'y'], ['x', 'From left', 'columns', 'w'], ['y', 'From top', 'rows', 'h']]

/** Exact size and position, for lining components up. */
export default function SizeFields({ component: c, layout, onChange }) {
  const apply = (name, limit, text) => {
    const value = Math.round(Number(text))
    if (text === '' || !Number.isFinite(value)) return
    const next = Math.min(limit, Math.max(name === 'w' || name === 'h' ? 1 : 0, value))
    if (next !== c[name]) onChange({ ...c, [name]: next })
  }
  return (
    <div className="pair">
      {FIELDS.map(([name, label, total, other]) => {
        const limit = layout[total] - c[other]
        return (
          <Field key={name} label={`${label} (max ${limit})`}>
            <input type="number" min="0" max={limit} key={c[name]} defaultValue={c[name]}
              onBlur={(e) => { apply(name, limit, e.target.value); e.target.value = c[name] }}
              onKeyDown={(e) => { if (e.key === 'Enter') e.currentTarget.blur() }} />
          </Field>
        )
      })}
    </div>
  )
}
