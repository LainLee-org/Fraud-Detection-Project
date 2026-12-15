import { useState } from 'react'
import PageHeader from '../components/PageHeader'
import { methodName, time } from '../components/format'
import { Card, ErrorNote, PaymentResult } from '../components/ui'
import useApi from '../hooks/useApi'
import { errorMessage, getReviews, recordReview } from '../services/api'

const VERDICTS = [
  ['CONFIRMED_FRAUD', 'Confirmed fraud', 'bg-danger text-white'],
  ['LEGITIMATE', 'Legitimate', 'bg-safe text-white'],
  ['ESCALATED', 'Escalate', 'border border-line bg-white'],
]

function Case({ item, analyst, onDone }) {
  const [note, setNote] = useState('')
  const [block, setBlock] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function decide(verdict) {
    setBusy(true)
    setError('')
    try {
      await recordReview(item.transaction_id, {
        analyst_id: analyst,
        verdict,
        note,
        block_account: block && verdict === 'CONFIRMED_FRAUD',
      })
      setNote('')
      await onDone()
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card className="animate-rise">
      <PaymentResult payment={item} />
      {item.report && (
        <p className="mt-3 rounded-md bg-warn-soft px-3 py-2 text-sm">
          <b>Customer says:</b> {item.report.reason}.
        </p>
      )}
      <p className="mt-3 border-t border-line pt-2 text-xs text-muted">
        <span className="font-mono">{item.transaction_id}</span> · {time(item.timestamp)} · customer{' '}
        {item.payer_id} · <b>{methodName(item.method)}</b> ·{' '}
        {item.method === 'transfer' ? `to ${item.recipient_name}` : `merchant ${item.merchant_id}`} · account{' '}
        <span className="font-mono">{item.beneficiary_id}</span> · {item.city}
      </p>
      <ErrorNote message={error} />
      {item.account_blocked ? (
        <p className="mt-3 text-sm text-danger">The receiving account is already blocked.</p>
      ) : (
        <label className="mt-3 flex items-start gap-2 text-sm">
          <input type="checkbox" className="mt-1" checked={block} onChange={(e) => setBlock(e.target.checked)} />
          <span>
            If fraud: also block account <span className="font-mono">{item.beneficiary_id}</span> for
            everyone. Do not tick this if the recipient is innocent.
          </span>
        </label>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <input
          className="min-w-48 flex-1 rounded-md border border-line px-3 py-2 text-sm"
          placeholder="Note (optional)"
          aria-label="Note"
          maxLength={500}
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
        {VERDICTS.map(([verdict, label, look]) => (
          <button
            key={verdict}
            type="button"
            disabled={busy || !analyst.trim()}
            onClick={() => decide(verdict)}
            className={`rounded-md px-3 py-2 text-sm font-medium disabled:opacity-50 ${look}`}
          >
            {label}
          </button>
        ))}
      </div>
    </Card>
  )
}

function Section({ title, hint, empty, items, analyst, onDone }) {
  return (
    <section className="mb-8">
      <h2 className="font-semibold">
        {title} ({items.length})
      </h2>
      {hint && <p className="mt-1 text-sm text-muted">{hint}</p>}
      <div className="mt-3 space-y-4">
        {items.length === 0 && <Card><p className="text-sm text-muted">{empty}</p></Card>}
        {items.map((item) => (
          <Case key={item.transaction_id} item={item} analyst={analyst} onDone={onDone} />
        ))}
      </div>
    </section>
  )
}

export default function ReviewQueue() {
  const { data, error, reload } = useApi(getReviews, 5000)
  const [analyst, setAnalyst] = useState('demo analyst')

  return (
    <>
      <PageHeader title="Analyst Review Queue" subtitle="A flag is only a candidate. You decide what it really is.">
        <label className="text-sm text-muted">
          Analyst name{' '}
          <input
            className="rounded-md border border-line bg-white px-3 py-1.5 text-ink"
            maxLength={60}
            value={analyst}
            onChange={(e) => setAnalyst(e.target.value)}
          />
        </label>
      </PageHeader>
      <ErrorNote message={error} />
      {data && (
        <>
          <Section
            title="Waiting for review"
            empty="No cases are waiting."
            items={data.filter((i) => i.status !== 'BLOCKED')}
            analyst={analyst}
            onDone={reload}
          />
          <Section
            title="Blocked by the system"
            hint="Already refused. Check these in case an honest customer was stopped. Clearing one does not send the payment."
            empty="No blocked payments to check."
            items={data.filter((i) => i.status === 'BLOCKED')}
            analyst={analyst}
            onDone={reload}
          />
        </>
      )}
    </>
  )
}
