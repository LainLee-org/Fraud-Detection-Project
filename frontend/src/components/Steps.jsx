import { Banknote, MapPinCheck, ScanSearch } from 'lucide-react'
import { useI18n } from '../i18n'

const TONE = {
  idle: 'border-line bg-white text-muted',
  safe: 'border-safe bg-safe-soft text-safe',
  warn: 'border-warn bg-warn-soft text-warn',
  danger: 'border-danger bg-danger-soft text-danger',
}
const CHECKS = {
  verified: ['safe', 'Checks passed'],
  warning: ['warn', 'Warning'],
  danger: ['danger', 'Danger'],
}

function destinationStep(check, sent) {
  if (check) return CHECKS[check.level]
  return ['idle', sent ? 'Not checked before sending' : 'Waiting']
}

// The strictest decision wins when several payments were sent together.
function fraudStep(results) {
  if (!results.length) return ['idle', 'Waiting']
  if (results.some((r) => r.decision === 'BLOCK')) return ['danger', 'Blocked']
  const reported = results.filter((r) => r.report)
  if (reported.some((r) => r.status === 'CONFIRMED_FRAUD')) return ['danger', 'Confirmed fraud']
  if (reported.some((r) => r.status !== 'CLEARED_LEGITIMATE')) return ['warn', 'Reported']
  const held = results.filter((r) => r.decision === 'REVIEW')
  if (held.some((r) => r.status === 'CONFIRMED_FRAUD')) return ['danger', 'Refused: fraud']
  if (held.length && held.every((r) => r.status === 'CLEARED_LEGITIMATE')) return ['safe', 'Cleared by the bank']
  if (held.length) return ['warn', 'Held for review']
  return ['safe', 'Approved']
}

function paymentStep(results) {
  const states = results.map((r) => r.payment?.status)
  if (states.includes('MISMATCH')) return ['danger', 'Mismatch']
  if (states.includes('MATCHED')) return ['safe', 'Matched']
  if (states.includes('READY')) return ['idle', 'Ready to pay']
  return ['idle', results.length ? 'Not paid' : 'Waiting']
}

/** Where the payment is: destination, fraud check, then the protected payment. */
export default function Steps({ check, results }) {
  const { t } = useI18n()
  const steps = [
    ['Destination', MapPinCheck, destinationStep(check, results.length > 0)],
    ['Fraud check', ScanSearch, fraudStep(results)],
    ['Payment', Banknote, paymentStep(results)],
  ]
  return (
    <ol className="mb-4 grid gap-2 sm:grid-cols-3">
      {steps.map(([name, Icon, [tone, label]], i) => (
        <li
          // A new key replays the animation when the step changes.
          key={`${name}-${label}`}
          className={`animate-rise flex items-center gap-3 rounded-[22px] border px-4 py-3 ${TONE[tone]}`}
          style={{ animationDelay: `${i * 150}ms` }}
        >
          <Icon className="h-6 w-6 shrink-0" aria-hidden="true" />
          <div>
            <p className="text-sm font-semibold text-ink">{i + 1}. {t(name)}</p>
            <p className="text-xs">{t(label)}</p>
          </div>
        </li>
      ))}
    </ol>
  )
}
