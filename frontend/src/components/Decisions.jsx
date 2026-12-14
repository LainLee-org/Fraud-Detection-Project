import SecurePayment from './SecurePayment'
import { Card, PaymentResult } from './ui'

/** The decisions for the payments just sent, each with its secure pay step. */
export default function Decisions({ results }) {
  return (
    <Card title="Decision">
      {results.length === 0 ? (
        <p className="text-sm text-muted">Send a payment to see the decision and its reasons.</p>
      ) : (
        results.map((r) => (
          <div key={r.transaction_id} className="border-t border-line py-3 first:border-0 first:pt-0">
            <PaymentResult payment={r} />
            <SecurePayment payment={r} />
            {r.decision === 'REVIEW' && (
              <p className="mt-2 text-xs text-muted">
                Held: it can be paid from Transactions if an analyst marks it legitimate.
              </p>
            )}
          </div>
        ))
      )}
    </Card>
  )
}
