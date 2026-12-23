import { useEffect, useRef, useState } from 'react'
import Screen from '../display/Screen.jsx'

/** The draft in full size, as the LED will show it. */
export default function Preview({ layout, plcId, live, shape, onClose }) {
  const dialog = useRef(null)
  const [[width, height], setSize] = useState([window.innerWidth, window.innerHeight])
  useEffect(() => {
    dialog.current.showModal()
    const resize = () => setSize([window.innerWidth, window.innerHeight])
    window.addEventListener('resize', resize)
    return () => window.removeEventListener('resize', resize)
  }, [])
  const w = Math.min(width, height * shape)
  return (
    <dialog ref={dialog} className="preview" onClose={onClose}>
      <div style={{ width: w, height: w / shape, margin: 'auto' }}>
        <Screen layout={layout} plcId={plcId} live={live} width={w} height={w / shape} />
      </div>
      <button autoFocus onClick={() => dialog.current.close()}>Close preview</button>
    </dialog>
  )
}
