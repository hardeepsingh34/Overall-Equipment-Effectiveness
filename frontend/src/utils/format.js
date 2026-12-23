export const percent = (value, digits = 1) => (value == null ? '–' : `${(value * 100).toFixed(digits)}%`)
export const count = (value) => (value == null ? '–' : value.toLocaleString('en-GB'))

export function duration(seconds) {
  const s = Math.max(0, Math.round(seconds))
  if (s < 60) return `${s} s`
  const minutes = Math.floor(s / 60)
  return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`
}

export const clock = (iso) =>
  new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })

/** iso is a plain date such as 2026-03-02 */
export const day = (iso) => new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', {
  weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
