/** A colour that can also be left at its default. */
export default function ColourInput({ label, value, fallback, onChange }) {
  return (
    <div className="field">
      <span>{label}</span>
      <div className="row actions left">
        <input type="color" aria-label={label} value={value ?? fallback} onChange={(e) => onChange(e.target.value)} />
        {value ? <button onClick={() => onChange(undefined)}>Default</button> : <small>Default</small>}
      </div>
    </div>
  )
}
