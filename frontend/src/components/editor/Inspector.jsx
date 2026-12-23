import Field from '../common/Field.jsx'
import AddressFields from './AddressFields.jsx'
import { CATALOGUE, FIGURES, HOURLY, isRatio, PIES, RATIOS } from './catalogue.js'
import ColourInput from './ColourInput.jsx'
import ColourRules from './ColourRules.jsx'
import ImagePicker from './ImagePicker.jsx'
import SizeFields from './SizeFields.jsx'

const STYLE_COLOURS = [['text', 'Text colour', '#ffffff'], ['background', 'Background', '#1c1c1c'], ['border', 'Border', '#333333']]

/** Settings of the chosen component. */
export default function Inspector({ component: c, layout, machines, screenPlc, onChange, onCopy, onRemove, onLayer }) {
  const { label, options, style: styles } = CATALOGUE[c.type]
  const has = (name) => options.includes(name)
  // Typing and colour dragging are grouped, so one undo reverts them.
  const set = (part, group) => onChange({ ...c, props: { ...c.props, ...part } }, group && `${c.id}-${group}`)
  const style = c.props.style ?? {}
  const setStyle = (part) => set({ style: { ...style, ...part } }, Object.keys(part)[0])
  const screenMachine = machines.find((m) => m.id === screenPlc)

  const chooseField = (field) => {
    const labels = Object.fromEntries(FIGURES)
    const part = { field }
    // Keep a label the admin wrote, and drop limits that no longer make sense.
    if (!c.props.label || c.props.label === labels[c.props.field]) part.label = labels[field]
    if (isRatio(field) !== isRatio(c.props.field)) part.colours = undefined
    set(part)
  }

  return (
    <div className="stack">
      <h2>{label}</h2>
      {has('machine') && (
        <Field label="Machine">
          <select value={c.props.machine ?? ''} onChange={(e) => set({ machine: e.target.value ? Number(e.target.value) : undefined })}>
            <option value="">{screenMachine ? `This screen's machine (${screenMachine.name})` : "This screen's machine"}</option>
            {machines.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
          </select>
        </Field>
      )}
      {(has('field') || has('ratio')) && (
        <Field label="Shows">
          <select value={c.props.field} onChange={(e) => chooseField(e.target.value)}>
            {(has('ratio') ? RATIOS : FIGURES).map(([name, text]) => <option key={name} value={name}>{text}</option>)}
          </select>
        </Field>
      )}
      {['hourly', 'pie'].filter(has).map((name) => {
        const [key, list] = name === 'pie' ? ['kind', PIES] : ['field', HOURLY]
        const labels = Object.fromEntries(list)
        return (
          <Field key={name} label="Shows">
            <select value={c.props[key]} onChange={(e) => set({ [key]: e.target.value,
              // Keep a title the admin wrote.
              ...((!c.props.label || c.props.label === labels[c.props[key]]) && { label: labels[e.target.value] }) })}>
              {list.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
            </select>
          </Field>
        )
      })}
      {has('line') && <ColourInput label="Line colour" value={c.props.colour} fallback="#338ced" onChange={(colour) => set({ colour }, 'line')} />}
      {has('kind') && (
        <Field label="Shows">
          <select value={c.props.kind} onChange={(e) => set({ kind: e.target.value,
            label: e.target.value === 'reject' ? 'Reject reasons' : 'Breakdown reasons' })}>
            <option value="reject">Reject reasons</option><option value="breakdown">Breakdown reasons</option>
          </select>
        </Field>
      )}
      {has('text') && <Field label="Text" name="text" required={false} maxLength={200} value={c.props.text ?? ''} onChange={(e) => set({ text: e.target.value }, 'words')} />}
      {has('label') && <Field label="Title" name="label" required={false} maxLength={80} value={c.props.label ?? ''} onChange={(e) => set({ label: e.target.value }, 'words')} />}
      {has('address') && <AddressFields key={c.id} props={c.props} plcId={c.props.machine ?? screenPlc} onChange={set} />}
      {has('image') && <ImagePicker value={c.props.image} onChange={(image) => set({ image })} />}
      {has('colours') && <ColourRules rules={c.props.colours} percent={isRatio(c.props.field)} onChange={(colours) => set({ colours }, 'rules')} />}

      {styles.includes('size') && (
        <Field label={`Text size: ${Math.round((style.size ?? 1) * 100)}% of the largest that fits`}>
          <input type="range" min="30" max="100" step="5" value={Math.round((style.size ?? 1) * 100)}
            onChange={(e) => setStyle({ size: e.target.value === '100' ? undefined : Number(e.target.value) / 100 })} />
        </Field>
      )}
      {styles.includes('align') && (
        <Field label="Align">
          <select value={style.align ?? ''} onChange={(e) => setStyle({ align: e.target.value || undefined })}>
            <option value="">Default</option><option value="left">Left</option><option value="center">Centre</option><option value="right">Right</option>
          </select>
        </Field>
      )}
      <div className="pair">
        {STYLE_COLOURS.filter(([name]) => styles.includes(name)).map(([name, text, fallback]) => (
          <ColourInput key={name} label={text} value={style[name]} fallback={fallback} onChange={(v) => setStyle({ [name]: v })} />
        ))}
      </div>
      <SizeFields component={c} layout={layout} onChange={onChange} />
      <div className="row">
        <button onClick={onCopy}>Duplicate</button>
        <button onClick={() => onLayer('front')}>To front</button>
        <button onClick={() => onLayer('back')}>To back</button>
        <button className="danger" onClick={onRemove}>Delete</button>
      </div>
      <small>Drag to move, or pull any side or corner to resize. Arrow keys move it, Shift and arrow keys resize it.</small>
    </div>
  )
}
