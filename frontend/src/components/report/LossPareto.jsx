import { useState } from 'react'
import { duration } from '../../utils/format.js'
import Pareto from './Pareto.jsx'

/** Lost time by 4M category, then by reason within the chosen category. */
export default function LossPareto({ losses }) {
  const [picked, setPicked] = useState(null)
  const category = losses.some((r) => r.category === picked) ? picked : null
  const row = (name) => (r) => ({ name: r[name], amount: r.seconds, count: r.count })
  return (
    <section className="card">
      <h2>Losses</h2>
      <p className="muted">The bars in full colour make up the first 80% of the lost time. Press a category to see only its reasons.</p>
      <h3>Level 1: category</h3>
      <Pareto heading="Category" rows={losses.map(row('category'))} show={duration} picked={category} onPick={setPicked} />
      <h3>Level 2: {category ? `reasons in ${category}` : 'all reasons'}</h3>
      <Pareto heading="Reason" rows={losses.filter((r) => !category || r.category === category).map(row('reason'))} show={duration} />
    </section>
  )
}
