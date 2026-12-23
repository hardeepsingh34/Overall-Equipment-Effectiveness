import { useCallback, useEffect, useState } from 'react'
import { addImage, deleteImage, listImages } from '../../api/editor.js'
import { useAction } from '../../hooks/useAction.js'
import Field from '../common/Field.jsx'

export default function ImagePicker({ value, onChange }) {
  const [images, setImages] = useState([])
  const { run, busy, error } = useAction()
  const load = useCallback(async () => setImages(await listImages()), [])
  useEffect(() => { run(load) }, [load])
  const upload = (event) => {
    const [file] = event.target.files
    event.target.value = ''
    if (file) run(async () => { const image = await addImage(file); await load(); onChange(image.id) })
  }
  return (
    <>
      <div className="pictures">
        {images.map((i) => (
          <button key={i.id} aria-pressed={i.id === value} title={i.name} onClick={() => onChange(i.id)}>
            <img src={`/api/images/${i.id}`} alt={i.name} />
          </button>
        ))}
      </div>
      <Field label="Add a picture" hint="PNG, JPEG or GIF, up to 2 MB">
        <input type="file" accept="image/png,image/jpeg,image/gif" disabled={busy} onChange={upload} />
      </Field>
      {images.some((i) => i.id === value) === false && images.length > 0 && <small>Choose a picture above.</small>}
      {error && <p className="bad">{error}</p>}
      <UnusedImages images={images.filter((i) => i.id !== value)} onDelete={(id) => run(async () => { await deleteImage(id); await load() })} />
    </>
  )
}

function UnusedImages({ images, onDelete }) {
  if (!images.length) return null
  return (
    <details>
      <summary>Delete pictures</summary>
      <ul className="plain">
        {images.map((i) => <li key={i.id}><span>{i.name}</span><button className="cell" onClick={() => onDelete(i.id)}>Delete</button></li>)}
      </ul>
    </details>
  )
}
