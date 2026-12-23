import { useCallback, useEffect, useRef, useState } from 'react'
import { saveDraft } from '../api/editor.js'

const DELAY = 800

/**
 * Saves the layout shortly after each change, one request at a time.
 * status: 'saved', 'saving' or 'error'.
 */
export function useDraft(slug, layout, onSaved) {
  const [status, setStatus] = useState('saved')
  const [error, setError] = useState('')
  const work = useRef({ saved: null, latest: null, mark: null, running: null, timer: null })
  const savedCallback = useRef(onSaved)
  savedCallback.current = onSaved

  const flush = useCallback(() => {
    const w = work.current
    clearTimeout(w.timer)
    if (w.running) return w.running
    if (w.latest === w.saved) return Promise.resolve(true)
    const run = async () => {
      setStatus('saving')
      try {
        while (w.latest !== w.saved) {
          const sending = w.latest
          const result = await saveDraft(slug, sending, w.mark)
          w.mark = result.base
          w.saved = sending
          savedCallback.current(result)
        }
        setStatus('saved')
        setError('')
        return true
      } catch (e) {
        setStatus('error')
        setError(e.message)
        return false
      } finally {
        w.running = null
      }
    }
    w.running = run()
    return w.running
  }, [slug])

  /** Call when a layout has just been loaded from the server. */
  const loaded = useCallback((next, mark) => {
    Object.assign(work.current, { saved: next, latest: next, mark })
    setStatus('saved')
    setError('')
  }, [])

  useEffect(() => {
    const w = work.current
    if (!layout || layout === w.saved) {
      w.latest = layout
      if (!w.running) { setStatus('saved'); setError('') } // undone before it was sent
      return undefined
    }
    w.latest = layout
    setStatus((s) => (s === 'error' ? s : 'saving'))
    w.timer = setTimeout(flush, DELAY)
    return () => clearTimeout(w.timer)
  }, [layout, flush])

  useEffect(() => {
    const warn = (event) => { if (work.current.latest !== work.current.saved) event.preventDefault() }
    window.addEventListener('beforeunload', warn)
    return () => { window.removeEventListener('beforeunload', warn); flush() }
  }, [flush])

  return { status, error, flush, loaded, mark: () => work.current.mark }
}
