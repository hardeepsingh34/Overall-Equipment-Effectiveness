import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { discardDraft, openEditor, publish } from '../../api/editor.js'
import Notice from '../../components/common/Notice.jsx'
import Canvas from '../../components/editor/Canvas.jsx'
import { place, refined } from '../../components/editor/catalogue.js'
import Inspector from '../../components/editor/Inspector.jsx'
import Preview from '../../components/editor/Preview.jsx'
import ScreenPanel from '../../components/editor/ScreenPanel.jsx'
import { useAction } from '../../hooks/useAction.js'
import { useDraft } from '../../hooks/useDraft.js'
import { useHistory } from '../../hooks/useHistory.js'
import { useLiveSocket } from '../../hooks/useLiveSocket.js'
import '../../styles/display.css'
import '../../styles/editor.css'

const SHAPES = [['16:9', 16 / 9], ['16:10', 16 / 10], ['4:3', 4 / 3], ['9:16 upright', 9 / 16]]
const STATUS = { saved: 'Draft saved', saving: 'Saving…', error: 'Not saved' }

export default function ScreenEditor() {
  const { slug } = useParams()
  return <Editor key={slug} slug={slug} />
}

function Editor({ slug }) {
  const { data: live, stale } = useLiveSocket()
  const [info, setInfo] = useState(null)
  const [selected, setSelected] = useState(null)
  const [shape, setShape] = useState(SHAPES[0][1])
  const [previewing, setPreviewing] = useState(false)
  const [message, setMessage] = useState('')
  const { run, busy, error } = useAction()
  const { value: layout, set, reset, undo, redo, canUndo, canRedo } = useHistory()
  const draft = useDraft(slug, layout, setInfo)

  const show = useCallback((next) => {
    setInfo(next)
    const fine = refined(next.layout)
    draft.loaded(fine, next.base)
    reset(fine)
    setSelected(null)
  }, [draft.loaded, reset])
  useEffect(() => { run(async () => show(await openEditor(slug))) }, [slug, show])

  // Ctrl+Z and Ctrl+Y, except while typing in a field, which has its own undo.
  useEffect(() => {
    const key = (event) => {
      if (!(event.ctrlKey || event.metaKey) || event.target.matches('input:not([type=color]):not([type=range]), select')) return
      const k = event.key.toLowerCase()
      if (k === 'z' || k === 'y') { event.preventDefault(); (k === 'y' || event.shiftKey ? redo : undo)() }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [undo, redo])

  if (!info || !layout || !live) return error ? <Notice kind="error">{error}</Notice> : <p className="muted">Loading…</p>

  const component = layout.components.find((c) => c.id === selected)
  const edit = (change, group) => { setMessage(''); set((now) => ({ ...now, components: change(now.components, now) }), group) }
  const update = (next, group) => edit((all) => all.map((c) => (c.id === next.id ? next : c)), group)
  const remove = (id) => { edit((all) => all.filter((c) => c.id !== id)); setSelected(null) }
  const add = (...args) => { const next = place(layout, ...args); edit((all) => [...all, next]); setSelected(next.id) }
  const layer = (to) => edit((all) => {
    const rest = all.filter((c) => c.id !== selected)
    return to === 'front' ? [...rest, component] : [component, ...rest]
  })
  const send = () => run(async () => {
    if (!await draft.flush()) return
    show(await publish(slug, draft.mark()))
    setMessage('Published. The LED updates within a few seconds.')
  })
  const discard = () => run(async () => {
    // eslint-disable-next-line no-alert
    if (!window.confirm('Delete all changes made since this screen was last published?')) return
    await draft.flush()
    show(await discardDraft(slug))
    setMessage('Changes deleted.')
  })

  return (
    <div className="editor">
      <div className="row spread wide">
        <div className="row actions"><Link to="/admin/screens">Screens</Link><h1>{info.name}</h1></div>
        <div className="row">
          <span className={draft.status === 'error' ? 'bad' : 'muted'} role="status">
            {info.has_draft || draft.status !== 'saved' ? STATUS[draft.status] : 'No unpublished changes'}
          </span>
          <button disabled={!canUndo} onClick={undo}>Undo</button>
          <button disabled={!canRedo} onClick={redo}>Redo</button>
          <select aria-label="Screen shape" value={shape} onChange={(e) => setShape(Number(e.target.value))}>
            {SHAPES.map(([name, value]) => <option key={name} value={value}>{name}</option>)}
          </select>
          <button onClick={() => setPreviewing(true)}>Preview</button>
          <button disabled={busy || !info.has_draft} onClick={discard}>Discard</button>
          <button className="primary" disabled={busy || (!info.has_draft && draft.status === 'saved')} onClick={send}>Publish</button>
        </div>
      </div>
      {(error || draft.error) && <Notice kind="error">{error || draft.error}</Notice>}
      {message && <Notice kind="success">{message}</Notice>}
      {stale && <Notice kind="error">Connection lost. The values shown are out of date.</Notice>}
      <div className="workspace">
        <Canvas layout={layout} plcId={info.plc_id} live={live} shape={shape} selected={selected}
          onSelect={setSelected} onChange={update} onRemove={remove} />
        <aside className="card">
          {component ? (
            <>
              <button onClick={() => setSelected(null)}>Back to components</button>
              <Inspector component={component} layout={layout} machines={live.machines} screenPlc={info.plc_id} onChange={update}
                onCopy={() => add(component.type, component.props, [component.w, component.h])}
                onRemove={() => remove(component.id)} onLayer={layer} />
            </>
          ) : <ScreenPanel info={info} onAdd={add} onReplace={(next) => { setMessage(''); set(refined(next)); setSelected(null) }} />}
        </aside>
      </div>
      {previewing && <Preview layout={layout} plcId={info.plc_id} live={live} shape={shape} onClose={() => setPreviewing(false)} />}
    </div>
  )
}
