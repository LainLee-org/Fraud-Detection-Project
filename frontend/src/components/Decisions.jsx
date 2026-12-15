import { useEffect } from 'react'
import { getPayments } from '../services/api'
import ReportPayment from './ReportPayment'
import SecurePayment from './SecurePayment'
import { Card, PaymentResult } from './ui'
import { useI18n } from '../i18n'

// Statuses an analyst can still change.
const WAITING = ['HELD_FOR_REVIEW', 'ESCALATED', 'REPORTED']
const NOTES = {
  HELD_FOR_REVIEW: 'Waiting for the bank to check it. This screen updates by itself.',
  ESCALATED: 'A senior analyst is checking it. Nothing has been paid.',
  CLEARED_LEGITIMATE: 'The bank checked this payment and cleared it. You can pay now.',
  CONFIRMED_FRAUD: 'The bank confirmed this was fraud. Nothing was paid.',
}
// After a report the money has already moved, so the wording differs.
const REPORT_NOTES = {
  REPORTED: 'Report sent. The bank is checking it; this screen updates by itself.',
  ESCALATED: 'A senior analyst is checking your report.',
  CLEARED_LEGITIMATE: 'The bank checked your report and found the payment legitimate.',
  CONFIRMED_FRAUD: 'The bank confirmed fraud. This app cannot return the money: contact your bank.',
}

/** The decisions for the payments just sent, each with its secure pay step. */
export default function Decisions({ results, onUpdate }) {
  const { t } = useI18n()
  // While a payment is held, ask every few seconds what the analyst decided.
  useEffect(() => {
    const held = results.filter((r) => WAITING.includes(r.status))
    if (!held.length) return undefined
    const id = setInterval(async () => {
      try {
        const all = await getPayments()
        for (const before of held) {
          const now = all.find((p) => p.transaction_id === before.transaction_id)
          if (now && now.status !== before.status) onUpdate(now)
        }
      } catch {
        // Try again on the next tick; the header already shows if the API is down.
      }
    }, 3000)
    return () => clearInterval(id)
  }, [results, onUpdate])

  return (
    <Card title="Decision">
      {results.length === 0 ? (
        <p className="text-sm text-muted">{t('Send a payment to see the decision and its reasons.')}</p>
      ) : (
        results.map((r, i) => (
          <div
            key={r.transaction_id}
            className="animate-rise border-t border-line py-3 first:border-0 first:pt-0"
            style={{ animationDelay: `${i * 300}ms` }}
          >
            <PaymentResult payment={r} />
            {/* Once paid, the matched or mismatch result says it all, unless it was reported. */}
            {!r.report && r.decision === 'REVIEW' && (!r.payment || r.payment.status === 'READY') && (
              <p key={r.status} className="animate-rise mt-2 text-sm font-medium" role="status">
                {t(NOTES[r.status])}
              </p>
            )}
            <SecurePayment payment={r} onPaid={onUpdate} />
            {r.report && (
              <p key={r.status} className="animate-rise mt-2 text-sm font-medium" role="status">
                {t(REPORT_NOTES[r.status])}
              </p>
            )}
            {!r.report && ['MATCHED', 'MISMATCH'].includes(r.payment?.status) && (
              <ReportPayment payment={r} onUpdate={onUpdate} />
            )}
          </div>
        ))
      )}
    </Card>
  )
}
