/** Plain dates such as 2026-03-02, and the days, weeks and months they start. */
export const iso = (date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
export const back = (days) => { const d = new Date(); d.setDate(d.getDate() - days); return iso(d) }

/** A date some days after another one. */
export function plus(date, days) {
  const d = new Date(`${date}T00:00:00Z`)
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().slice(0, 10)
}

/** The first and last day of the month that is `ago` months before `month` (2026-03). */
export function monthOf(month, ago = 0) {
  const [year, number] = month.split('-').map(Number)
  const first = new Date(Date.UTC(year, number - 1 - ago, 1)).toISOString().slice(0, 10)
  const last = new Date(Date.UTC(year, number - ago, 0)).toISOString().slice(0, 10)
  return { first, last }
}

const text = (date, options) => new Date(`${date}T00:00:00Z`).toLocaleDateString('en-GB', { ...options, timeZone: 'UTC' })
export const monthName = (date) => text(date, { month: 'long', year: 'numeric' })

/** How a chart names a period, briefly on its axis and in full in its tooltip. */
export const UNITS = {
  day: { label: 'Day', next: (d) => plus(d, 1), short: (d) => text(d, { day: 'numeric', month: 'short' }),
    long: (d) => text(d, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' }) },
  week: { label: 'Week', next: (d) => plus(d, 7), short: (d) => text(d, { day: 'numeric', month: 'short' }),
    long: (d) => `Week from ${text(d, { day: 'numeric', month: 'short', year: 'numeric' })}` },
  month: { label: 'Month', next: (d) => plus(monthOf(d.slice(0, 7)).last, 1), short: (d) => text(d, { month: 'short', year: '2-digit' }), long: monthName },
}
