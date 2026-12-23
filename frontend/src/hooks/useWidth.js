import { useEffect, useRef, useState } from 'react'

/** The width of an element in pixels, kept up to date: [ref, width] */
export function useWidth() {
  const holder = useRef(null)
  const [width, setWidth] = useState(0)
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width))
    observer.observe(holder.current)
    return () => observer.disconnect()
  }, [])
  return [holder, width]
}
