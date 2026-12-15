import { Ban, CircleCheck, Clock, Flag } from 'lucide-react'
import { dzd, words } from './format'

const LOOK = {
  APPROVE: 'bg-safe-soft text-safe',
  REVIEW: 'bg-warn-soft text-warn',
  BLOCK: 'bg-danger-soft text-danger',
}

export function DecisionBadge({ decision }) {
  return (
    <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold ${LOOK[decision]}`}>
      {decision}
    </span>
  )
}

export function Card({ title, children, className = '' }) {
  return (
    <section className={`rounded-3xl bg-card p-5 md:p-6 ${className}`}>
      {title && <h2 className="mb-4 text-lg font-semibold">{title}</h2>}
      {children}
    </section>
  )
}

export function ErrorNote({ message }) {
  if (!message) return null
  return (
    <p role="alert" className="mb-4 rounded-2xl bg-danger-soft px-4 py-2 text-sm text-danger">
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

const FIRST_STATUS = ['APPROVED', 'HELD_FOR_REVIEW', 'BLOCKED']

const BANNER = {
  APPROVE: ['Approved', CircleCheck, 'border-safe bg-safe-soft', 'text-safe'],
  REVIEW: ['Held for review', Clock, 'border-warn bg-warn-soft', 'text-warn'],
  BLOCK: ['Blocked', Ban, 'border-danger bg-danger-soft', 'text-danger'],
}

// What a held payment turns into once an analyst has decided.
const DECIDED = {
  CLEARED_LEGITIMATE: ['Cleared by the bank', CircleCheck, 'border-safe bg-safe-soft', 'text-safe'],
  CONFIRMED_FRAUD: ['Refused: fraud', Ban, 'border-danger bg-danger-soft', 'text-danger'],
}

const AFTER_REPORT = {
  REPORTED: ['Reported by customer', Flag, 'border-warn bg-warn-soft', 'text-warn'],
  ESCALATED: ['Reported: escalated', Flag, 'border-warn bg-warn-soft', 'text-warn'],
  CLEARED_LEGITIMATE: ['Checked: legitimate', CircleCheck, 'border-safe bg-safe-soft', 'text-safe'],
  CONFIRMED_FRAUD: ['Confirmed fraud', Ban, 'border-danger bg-danger-soft', 'text-danger'],
}

/** The decision, large enough to read from the back of a room, then the reasons. */
export function PaymentResult({ payment }) {
  const [title, Icon, box, tone] =
    (payment.report && AFTER_REPORT[payment.status]) ||
    (payment.decision === 'REVIEW' && DECIDED[payment.status]) ||
    BANNER[payment.decision]
  return (
    <div>
      {/* A new key replays the animation when the analyst's answer arrives. */}
      <div key={title} className={`animate-rise mb-2 flex items-center gap-3 rounded-2xl border-l-4 px-4 py-3 ${box}`}>
        <Icon className={`animate-pop h-9 w-9 shrink-0 ${tone}`} aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <p className={`text-xl font-semibold leading-tight ${tone}`}>{title}</p>
          <p className="text-xs text-muted">
            model score {payment.score.toFixed(2)}
            {/* Only mention the status once it says more than the title does. */}
            {!FIRST_STATUS.includes(payment.status) && ` · ${words(payment.status)}`}
          </p>
        </div>
        <p className="text-xl font-semibold whitespace-nowrap">{dzd(payment.amount_dzd)}</p>
      </div>
      <Reasons reasons={payment.reasons} />
    </div>
  )
}
