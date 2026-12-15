import { useState } from 'react'
import { Flag } from 'lucide-react'
import { errorMessage, reportPayment } from '../services/api'
import { useI18n } from '../i18n'

const REASONS = [
  ['not_received', 'What I paid for never arrived'],
  ['wrong_recipient', 'The money went to the wrong shop or person'],
  ['not_me', 'I did not make this payment'],
]

/** Lets the customer report a payment that was sent. An analyst decides what it was. */
export default function ReportPayment({ payment, onUpdate }) {
  const { t } = useI18n()
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState(REASONS[0][0])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function send(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      onUpdate(await reportPayment(payment.transaction_id, { payer_id: payment.payer_id, reason }))
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  if (!open) {
    return (
      <button type="button" className="mt-2 flex items-center gap-1.5 text-sm text-danger" onClick={() => setOpen(true)}>
        <Flag className="h-4 w-4" aria-hidden="true" />
        {t('Report this payment')}
      </button>
    )
  }
  return (
    <form onSubmit={send} className="animate-rise mt-2 rounded-[18px] border border-line p-3 text-sm">
      <label>
        {t('What is wrong?')}
        <select className="mt-1 w-full rounded-[14px] border border-line bg-white px-3 py-2" value={reason} onChange={(e) => setReason(e.target.value)}>
          {REASONS.map(([value, label]) => (
            <option key={value} value={value}>{t(label)}</option>
          ))}
        </select>
      </label>
      <div className="mt-2 flex gap-2">
        <button type="submit" disabled={busy} className="rounded-full bg-danger px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50">
          {t('Send report')}
        </button>
        <button type="button" className="rounded-full border border-line px-3 py-1.5 text-xs" onClick={() => setOpen(false)}>
          {t('Cancel')}
        </button>
      </div>
      {error && <p role="alert" className="mt-2 text-danger">{t(error)}</p>}
    </form>
  )
}
