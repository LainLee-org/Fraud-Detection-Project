import { useState } from 'react'
import { errorMessage, payPayment } from '../services/api'
import { dzd } from './format'
import { useI18n } from '../i18n'

const BUTTON = 'rounded-full border border-line bg-white px-3 py-1.5 text-xs hover:bg-surface disabled:opacity-50'

/** The pay step for an approved payment. Renders nothing if the payment may not be sent. */
export default function SecurePayment({ payment, onPaid }) {
  const { t } = useI18n()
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
            {t('Pay {amount}', { amount: dzd(payment.amount_dzd) })}
          </button>
          <span className="text-xs text-muted">{t('Demo attacks:')}</span>
          <button type="button" className={BUTTON} disabled={busy} onClick={() => send({ amount_dzd: payment.amount_dzd * 10 })}>
            {t('Changed amount')}
          </button>
          <button type="button" className={BUTTON} disabled={busy} onClick={() => send({ simulate: 'underpaid' })}>
            {t(payment.method === 'transfer' ? 'Recipient underpaid' : 'Shop underpaid')}
          </button>
        </div>
      )}
      {state.status === 'MATCHED' && (
        <p className="animate-rise rounded-[14px] bg-safe-soft px-3 py-2 text-safe">
          {t('Matched: {a} left the customer and {b} arrived (simulated).', { a: dzd(state.debited_dzd), b: dzd(state.received_dzd) })}
        </p>
      )}
      {state.status === 'MISMATCH' && (
        <p role="alert" className="animate-alarm rounded-full bg-danger-soft px-3 py-2 text-danger">
          {t('Mismatch: {a} left the customer but only {b} arrived (simulated).', { a: dzd(state.debited_dzd), b: dzd(state.received_dzd) })}
        </p>
      )}
      {error && (
        <p role="alert" className="animate-alarm mt-2 rounded-full bg-danger-soft px-3 py-2 text-danger">
          {t('Rejected: {e}', { e: t(error) })}
        </p>
      )}
    </div>
  )
}
