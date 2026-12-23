import { useEffect, useRef } from 'react'

/**
 * Calls work again and again, waiting for each call to finish first.
 * Pauses while the tab is hidden, so forgotten admin tabs do not keep reading the
 * PLC. Do not use it for LED screens: some browsers wrongly report being hidden.
 */
export function usePolling(work, milliseconds, active) {
  const latest = useRef(work)
  latest.current = work
  useEffect(() => {
    if (!active) return undefined
    let stopped = false
    let timer
    const tick = async () => {
      if (!document.hidden) await latest.current(() => stopped)
      if (!stopped) timer = setTimeout(tick, milliseconds)
    }
    tick()
    return () => { stopped = true; clearTimeout(timer) }
  }, [milliseconds, active])
}
