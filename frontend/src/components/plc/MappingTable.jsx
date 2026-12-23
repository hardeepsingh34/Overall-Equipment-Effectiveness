function show(value) {
  if (value === undefined || value === null) return ''
  if (typeof value === 'boolean') return value ? 'On' : 'Off'
  return value.toLocaleString('en-GB', { maximumFractionDigits: 3 })
}

/** rows: { [field]: { address, data_type, scale } }, values: { [field]: { value, error } } */
export default function MappingTable({ fields, rows, values, onChange }) {
  return (
    <div className="scroll">
      <table className="mapping">
        <thead><tr><th>Field</th><th>Address</th><th>Type</th><th>Scale</th><th>Live value</th></tr></thead>
        <tbody>
          {fields.map((f) => {
            const row = rows[f.name]
            const live = row.address.trim() ? values[f.name] : undefined
            const change = (part) => onChange(f.name, { ...row, ...part })
            return (
              <tr key={f.name}>
                <th scope="row">{f.label}{f.hint && <small>{f.hint}</small>}</th>
                <td><input aria-label={`${f.label} address`} value={row.address} maxLength={40}
                  placeholder="Not used" onChange={(e) => change({ address: e.target.value })} /></td>
                <td><select aria-label={`${f.label} type`} value={row.data_type}
                  onChange={(e) => change({ data_type: e.target.value })}>
                  {f.types.map((t) => <option key={t}>{t}</option>)}</select></td>
                <td>{f.types[0] !== 'BOOL' && (
                  <input aria-label={`${f.label} scale`} type="number" min="0" step="any" value={row.scale}
                    onChange={(e) => change({ scale: e.target.value })} />)}</td>
                <td className={live?.error ? 'bad' : 'live'}>{live?.error ?? show(live?.value)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
