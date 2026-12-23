export default function Field({ label, hint, children, ...input }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children ?? <input required {...input} />}
      {hint && <small>{hint}</small>}
    </label>
  )
}
