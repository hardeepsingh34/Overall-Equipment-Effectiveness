import { useEffect, useState } from 'react'
import { useParams } from 'react-router'
import { getDisplay } from '../api/displays.js'
import Screen from '../components/display/Screen.jsx'
import { useLiveSocket } from '../hooks/useLiveSocket.js'
import '../styles/display.css'

const windowSize = () => [window.innerWidth, window.innerHeight]

/** Full-screen page for one LED. It must recover from every problem by itself. */
export default function Display() {
  const { slug } = useParams()
  const { data, stale } = useLiveSocket()
  const [display, setDisplay] = useState(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [[width, height], setSize] = useState(windowSize)
  const version = data && data.versions[slug]

  useEffect(() => {
    const resize = () => setSize(windowSize())
    window.addEventListener('resize', resize)
    return () => window.removeEventListener('resize', resize)
  }, [])

  // Load the layout at the start, whenever it changes, and again after a failure.
  useEffect(() => {
    let timer
    let stopped = false
    getDisplay(slug).then(
      (next) => { if (!stopped) { setDisplay(next); setError('') } },
      (e) => {
        if (stopped) return
        setError(e.status === 404 ? e.message : '')
        timer = setTimeout(() => setAttempt((n) => n + 1), 5000)
      })
    return () => { stopped = true; clearTimeout(timer) }
  }, [slug, version, attempt])

  useEffect(() => { if (display) document.title = display.name }, [display])

  if (!display || !data) {
    return <div className="led-page"><div className="led-wait">{error || 'Connecting to the OEE server…'}</div></div>
  }
  return (
    <div className="led-page">
      <Screen layout={display.layout} plcId={display.plc_id} live={data} width={width} height={height} />
      {(stale || !data.collector_running) && (
        <div className="led-alert" role="alert">
          {stale ? 'Connection lost. These figures are out of date.' : 'Not recording. The figures are out of date.'}
        </div>
      )}
    </div>
  )
}
