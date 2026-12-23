import { useEffect, useState } from 'react'
import { getReport } from '../api/reports.js'

/** Loads a report again whenever the filter changes. filter: { first, last, machine }, or null for none */
export function useReport(filter) {
  const [state, setState] = useState({ report: null, error: '' })
  const { first, last, machine = '' } = filter ?? {}
  useEffect(() => {
    let current = true // a slow answer must not replace a newer one
    if (!first || !last) return undefined
    getReport({ first, last, machine }).then(
      (report) => { if (current) setState({ report, error: '' }) },
      (e) => { if (current) setState({ report: null, error: e.message }) })
    return () => { current = false }
  }, [first, last, machine])
  return state
}
