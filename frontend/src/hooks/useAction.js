import { useState } from 'react'

/** Runs a request while tracking whether it is busy and what went wrong. */
export function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const run = async (work) => {
    setBusy(true)
    setError('')
    try {
      return await work()
    } catch (e) {
      setError(e.message)
      return undefined
    } finally {
      setBusy(false)
    }
  }
  return { run, busy, error }
}
