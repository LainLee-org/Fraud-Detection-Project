import { useState } from 'react'
import { errorMessage, payPayment } from '../services/api'
import { dzd } from './format'

const BUTTON = 'rounded-full bg-white px-3.5 py-1.5 text-xs hover:bg-accent hover:text-white disabled:opacity-50'

/** The pay step for an approved payment. Renders nothing if the payment may not be sent. */
export default function SecurePayment({ payment, onPaid }) {
  const [paid, setPaid] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const state = paid ?? payment.payment
  if (!state) return null

  // `changes` lets the demo imitate tampering between approval and payment.
  async function send(changes = {}) {
    setBusy(true)
    setError('')
    try {
      const result = await payPayment(payment.transaction_id, {
        payer_id: payment.payer_id,
        recipient_id: payment.beneficiary_id,
        amount_dzd: payment.amount_dzd,
        ...changes,
      })
      setPaid(result.payment)
      onPaid?.(result)
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mt-2 text-sm">
      {state.status === 'READY' && (
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => send()}
            className="rounded-full bg-accent px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
          >
            Pay {dzd(payment.amount_dzd)}
          </button>
          <span className="text-xs text-muted">Demo attacks:</span>
          <button type="button" className={BUTTON} disabled={busy} onClick={() => send({ amount_dzd: payment.amount_dzd * 10 })}>
            Changed amount
          </button>
          <button type="button" className={BUTTON} disabled={busy} onClick={() => send({ simulate: 'underpaid' })}>
            {payment.method === 'transfer' ? 'Recipient underpaid' : 'Shop underpaid'}
          </button>
        </div>
      )}
      {state.status === 'MATCHED' && (
        <p className="animate-rise rounded-2xl bg-safe-soft px-3 py-2 text-safe">
          Matched: {dzd(state.debited_dzd)} left the customer and {dzd(state.received_dzd)} arrived (simulated).
        </p>
      )}
      {state.status === 'MISMATCH' && (
        <p role="alert" className="animate-alarm rounded-2xl bg-danger-soft px-3 py-2 text-danger">
          Mismatch: {dzd(state.debited_dzd)} left the customer but only {dzd(state.received_dzd)} arrived (simulated).
        </p>
      )}
      {error && (
        <p role="alert" className="animate-alarm mt-2 rounded-2xl bg-danger-soft px-3 py-2 text-danger">
          Rejected: {error}
        </p>
      )}
    </div>
  )
}
