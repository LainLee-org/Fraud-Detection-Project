import { Ban, CircleCheck, Clock, Flag } from 'lucide-react'
import { dzd, words } from './format'
import { useI18n } from '../i18n'

const LOOK = {
  APPROVE: 'bg-safe-soft text-safe',
  REVIEW: 'bg-warn-soft text-warn',
  BLOCK: 'bg-danger-soft text-danger',
}

export function DecisionBadge({ decision }) {
  const { t } = useI18n()
  return (
    <span className={`inline-block rounded px-2 py-0.5 text-xs font-semibold ${LOOK[decision]}`}>
      {t(decision)}
    </span>
  )
}

export function Card({ title, children, className = '' }) {
  const { t } = useI18n()
  return (
    <section className={`cb-pane p-5 ${className}`}>
      {title && <h2 className="mb-3 text-[15px] font-semibold">{t(title)}</h2>}
      {children}
    </section>
  )
}

export function ErrorNote({ message }) {
  const { t } = useI18n()
  if (!message) return null
  return (
    <p role="alert" className="mb-4 rounded-full bg-danger-soft px-3 py-2 text-sm text-danger">
      {t(message)}
    </p>
  )
}

export function Reasons({ reasons }) {
  const { t } = useI18n()
  if (!reasons.length) return <p className="text-sm text-muted">{t('No warning signs found.')}</p>
  return (
    <ul className="list-disc space-y-0.5 pl-5 text-sm">
      {reasons.map((r) => (
        <li key={r}>{t(r)}</li>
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
  const { t } = useI18n()
  const [title, Icon, box, tone] =
    (payment.report && AFTER_REPORT[payment.status]) ||
    (payment.decision === 'REVIEW' && DECIDED[payment.status]) ||
    BANNER[payment.decision]
  return (
    <div>
      {/* A new key replays the animation when the analyst's answer arrives. */}
      <div key={title} className={`animate-rise mb-2 flex items-center gap-3 rounded-[22px] border-l-4 px-4 py-3 ${box}`}>
        <Icon className={`animate-pop h-9 w-9 shrink-0 ${tone}`} aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <p className={`text-xl font-semibold leading-tight ${tone}`}>{t(title)}</p>
          <p className="text-xs text-muted">
            {t('model score {score}', { score: payment.score.toFixed(2) })}
            {/* Only mention the status once it says more than the title does. */}
            {!FIRST_STATUS.includes(payment.status) && ` · ${t(words(payment.status))}`}
          </p>
        </div>
        <p className="text-xl font-semibold whitespace-nowrap">{dzd(payment.amount_dzd)}</p>
      </div>
      <Reasons reasons={payment.reasons} />
    </div>
  )
}
