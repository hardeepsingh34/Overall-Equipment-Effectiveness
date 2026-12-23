export async function api(path, { method = 'GET', body, signal } = {}) {
  let res
  try {
    res = await fetch(`/api/${path}`, {
      method, signal,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body && JSON.stringify(body),
    })
  } catch (err) {
    if (err.name === 'AbortError') throw err
    throw new Error('Cannot reach the server. Check that main.py is running.')
  }
  const data = await res.json().catch(() => null)
  if (res.ok) return data
  const detail = data?.detail
  if (Array.isArray(detail)) {
    throw new Error(detail.map((d) => `${d.loc.at(-1)}: ${d.msg}`).join('. '))
  }
  throw new Error(detail || 'Cannot reach the server. Check that main.py is running.')
}

export function filterQuery(f) {
  const q = new URLSearchParams()
  if (f.period === 'custom') {
    q.set('start', f.start)
    q.set('end', f.end)
  } else {
    q.set('days', f.period)
  }
  f.machines.forEach((m) => q.append('machine', m))
  f.shifts.forEach((s) => q.append('shift', s))
  return q.toString()
}

export const pct = (v, digits = 1) => (v == null ? 'n/a' : `${(v * 100).toFixed(digits)}%`)

export const day = (iso, options = { day: 'numeric', month: 'short', year: 'numeric' }) =>
  new Date(iso).toLocaleDateString('en-GB', { ...options, timeZone: 'UTC' })
