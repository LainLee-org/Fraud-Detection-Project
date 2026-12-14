import { dzd, words } from './format'

const LOOK = {
  APPROVE: 'bg-safe-soft text-safe',
  REVIEW: 'bg-warn-soft text-warn',
  BLOCK: 'bg-danger-soft text-danger',
}

export function DecisionBadge({ decision }) {
  return (
    <span className={`inline-block rounded px-2 py-0.5 text-xs font-semibold ${LOOK[decision]}`}>
      {decision}
    </span>
  )
}

export function Card({ title, children, className = '' }) {
  return (
    <section className={`rounded-lg border border-line bg-white p-5 ${className}`}>
      {title && <h2 className="mb-3 font-semibold">{title}</h2>}
      {children}
    </section>
  )
}

export function ErrorNote({ message }) {
  if (!message) return null
  return (
    <p role="alert" className="mb-4 rounded-md bg-danger-soft px-3 py-2 text-sm text-danger">
      {message}
    </p>
  )
}

export function Reasons({ reasons }) {
  if (!reasons.length) return <p className="text-sm text-muted">No warning signs found.</p>
  return (
    <ul className="list-disc space-y-0.5 pl-5 text-sm">
      {reasons.map((r) => (
        <li key={r}>{r}</li>
      ))}
    </ul>
  )
}

export function PaymentResult({ payment }) {
  return (
    <div className="border-t border-line py-3 first:border-0 first:pt-0">
      <div className="mb-1 flex flex-wrap items-center gap-2 text-sm">
        <DecisionBadge decision={payment.decision} />
        <span className="font-medium">{dzd(payment.amount_dzd)}</span>
        <span className="text-muted">
          model score {payment.score.toFixed(2)} · {words(payment.status)}
        </span>
      </div>
      <Reasons reasons={payment.reasons} />
    </div>
  )
}
