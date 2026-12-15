import { Banknote, MapPinCheck, ScanSearch } from 'lucide-react'

// Text and icon-tile colours on the black card.
const TONE = {
  idle: ['text-slate-400', 'bg-white/10 text-slate-300'],
  safe: ['text-emerald-300', 'bg-emerald-400/20 text-emerald-300'],
  warn: ['text-amber-300', 'bg-amber-400/20 text-amber-300'],
  danger: ['text-red-300', 'bg-red-400/20 text-red-300'],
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
  const steps = [
    ['Destination', MapPinCheck, destinationStep(check, results.length > 0)],
    ['Fraud check', ScanSearch, fraudStep(results)],
    ['Payment', Banknote, paymentStep(results)],
  ]
  return (
    <section className="rounded-3xl bg-ink p-5 text-white md:p-6">
      <h2 className="text-lg font-semibold">Payment progress</h2>
      <ol className="mt-4 space-y-3">
        {steps.map(([name, Icon, [tone, label]], i) => (
          <li
            // A new key replays the animation when the step changes.
            key={`${name}-${label}`}
            className="animate-rise flex items-center gap-3"
            style={{ animationDelay: `${i * 150}ms` }}
          >
            <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl ${TONE[tone][1]}`}>
              <Icon className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <p className="text-sm font-semibold">{i + 1}. {name}</p>
              <p className={`text-xs ${TONE[tone][0]}`}>{label}</p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  )
}
