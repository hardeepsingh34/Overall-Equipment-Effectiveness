import { useEffect, useState } from 'react'

const STALE_AFTER = 10000
const LONGEST_WAIT = 10000

/**
 * Live figures for an LED screen, reconnecting for as long as it takes.
 * Returns { data, stale }. stale is true when nothing has arrived for 10 seconds.
 */
export function useLiveSocket() {
  const [data, setData] = useState(null)
  const [stale, setStale] = useState(false)

  useEffect(() => {
    let socket
    let timer
    let stopped = false
    let wait = 1000
    let last = Date.now()
    let build

    const connect = () => {
      const scheme = window.location.protocol === 'https:' ? 'wss' : 'ws'
      socket = new WebSocket(`${scheme}://${window.location.host}/ws/live`)
      socket.onmessage = (event) => {
        const next = JSON.parse(event.data)
        // The website was updated, so load the new version of this page.
        if (build && next.build && next.build !== build) window.location.reload()
        build = next.build || build
        last = Date.now()
        wait = 1000
        setData(next)
        setStale(false)
      }
      socket.onclose = () => {
        if (stopped) return
        timer = setTimeout(connect, wait)
        wait = Math.min(wait * 2, LONGEST_WAIT)
      }
    }
    connect()

    const watch = setInterval(() => {
      const silent = Date.now() - last
      if (silent > STALE_AFTER) setStale(true)
      // A lost Wi-Fi link can look open for minutes, so give up on it.
      if (silent > 2 * STALE_AFTER && socket.readyState === WebSocket.OPEN) {
        last = Date.now() - STALE_AFTER
        socket.close()
      }
    }, 1000)

    return () => {
      stopped = true
      clearTimeout(timer)
      clearInterval(watch)
      socket.close()
    }
  }, [])

  return { data, stale }
}
