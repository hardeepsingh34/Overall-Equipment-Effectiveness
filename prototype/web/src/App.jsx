import { useCallback, useEffect, useState } from 'react'
import { api } from './api.js'
import Dashboard from './Dashboard.jsx'
import EnterData from './EnterData.jsx'

const page = () => (window.location.hash === '#/enter' ? 'enter' : 'dashboard')

export default function App() {
  const [current, setCurrent] = useState(page)
  const [options, setOptions] = useState(null)
  const [error, setError] = useState('')
  // Kept here so the filters survive switching pages.
  const [filters, setFilters] = useState({
    period: '30', start: '', end: '', machines: [], shifts: [], target: 85,
  })

  const refresh = useCallback(
    () => api('options').then((o) => { setOptions(o); setError('') }, (e) => setError(e.message)),
    [])

  useEffect(() => {
    refresh()
    const onHash = () => setCurrent(page())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [refresh])

  return (
    <>
      <header>
        <strong>OEE dashboard</strong>
        <nav>
          <a href="#/" aria-current={current === 'dashboard' ? 'page' : undefined}>Dashboard</a>
          <a href="#/enter" aria-current={current === 'enter' ? 'page' : undefined}>Enter data</a>
        </nav>
      </header>
      <main>
        {error && (
          <p className="note error" role="alert">
            {error} <button onClick={refresh}>Try again</button>
          </p>
        )}
        {options && (current === 'enter'
          ? <EnterData options={options} refresh={refresh} />
          : <Dashboard options={options} filters={filters} setFilters={setFilters} />)}
      </main>
    </>
  )
}
