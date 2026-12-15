import { useState } from 'react'
import { Link } from 'react-router-dom'
import CaseAssistant from '../components/CaseAssistant'
import PageHeader from '../components/PageHeader'
import { methodName, time } from '../components/format'
import { Card, ErrorNote, PaymentResult } from '../components/ui'
import useApi from '../hooks/useApi'
import { errorMessage, getReviews, recordReview } from '../services/api'
import { useI18n } from '../i18n'

const VERDICTS = [
  ['CONFIRMED_FRAUD', 'Confirmed fraud', 'bg-danger text-white'],
  ['LEGITIMATE', 'Legitimate', 'bg-safe text-white'],
  ['ESCALATED', 'Escalate', 'border border-line bg-white'],
]

function Case({ item, analyst, onDone }) {
  const { t } = useI18n()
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
        <p className="mt-3 rounded-[14px] bg-warn-soft px-3 py-2 text-sm">
          <b>{t('Customer says:')}</b> {t(item.report.reason)}.
        </p>
      )}
      <CaseAssistant id={item.transaction_id} />
      <p className="mt-3 border-t border-line pt-2 text-xs text-muted">
        <span className="font-mono">{item.transaction_id}</span> · {time(item.timestamp)} · {t('customer {id}', { id: item.payer_id })} · <b>{t(methodName(item.method))}</b> ·{' '}
        {item.method === 'transfer' ? t('to {name}', { name: item.recipient_name }) : t('merchant {id}', { id: item.merchant_id })} · {t('account')}{' '}
        <span className="font-mono">{item.beneficiary_id}</span> · {item.city} ·{' '}
        <Link to={`/transactions/${item.transaction_id}/report`} className="font-semibold underline underline-offset-2">{t('Case report')}</Link>
      </p>
      <ErrorNote message={error} />
      {item.account_blocked ? (
        <p className="mt-3 text-sm text-danger">{t('The receiving account is already blocked.')}</p>
      ) : (
        <label className="mt-3 flex items-start gap-2 text-sm">
          <input type="checkbox" className="mt-1" checked={block} onChange={(e) => setBlock(e.target.checked)} />
          <span>
            {t('If fraud: also block account {id} for everyone. Do not tick this if the recipient is innocent.', { id: item.beneficiary_id })}
          </span>
        </label>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <input
          className="min-w-48 flex-1 rounded-[14px] border border-line px-3 py-2 text-sm"
          placeholder={t('Note (optional)')}
          aria-label={t('Note')}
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
            className={`rounded-full px-3 py-2 text-sm font-medium disabled:opacity-50 ${look}`}
          >
            {t(label)}
          </button>
        ))}
      </div>
    </Card>
  )
}

function Section({ title, hint, empty, items, analyst, onDone }) {
  const { t } = useI18n()
  return (
    <section className="mb-8">
      <h2 className="font-semibold">
        {t(title)} ({items.length})
      </h2>
      {hint && <p className="mt-1 text-sm text-muted">{t(hint)}</p>}
      <div className="mt-3 space-y-4">
        {items.length === 0 && <Card><p className="text-sm text-muted">{t(empty)}</p></Card>}
        {items.map((item) => (
          <Case key={item.transaction_id} item={item} analyst={analyst} onDone={onDone} />
        ))}
      </div>
    </section>
  )
}

export default function ReviewQueue() {
  const { t } = useI18n()
  const { data, error, reload } = useApi(getReviews, 5000)
  const [analyst, setAnalyst] = useState('demo analyst')

  return (
    <>
      <PageHeader title="Analyst Review Queue" subtitle="A flag is only a candidate. You decide what it really is.">
        <label className="text-sm text-muted">
          {t('Analyst name')}{' '}
          <input
            className="rounded-full border border-line bg-white px-3 py-1.5 text-ink"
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
