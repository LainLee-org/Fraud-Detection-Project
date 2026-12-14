import { useState } from 'react'
import MethodTabs from '../components/MethodTabs'
import PageHeader from '../components/PageHeader'
import { Card, ErrorNote } from '../components/ui'
import PrecisionRecall from '../components/PrecisionRecall'
import useApi from '../hooks/useApi'
import { getEvaluation, getSummary, getTransferEvaluation } from '../services/api'

function Stat({ label, value, tone = '' }) {
  return (
    <Card>
      <p className="text-sm text-muted">{label}</p>
      <p className={`mt-1 text-3xl font-semibold ${tone}`}>{value}</p>
    </Card>
  )
}

const percent = (x) => `${(x * 100).toFixed(1)}%`

function TestResults({ load }) {
  const { data: test, error } = useApi(load)

  return (
    <Card title="Model test results (synthetic data)">
      <ErrorNote message={error} />
      {test && (
        <>
          <p className="mb-3 text-sm text-muted">
            Rules and {test.model} together, on {test.payments.toLocaleString('en-GB')} later payments
            ({test.start} to {test.end}) that were not used for training. These are test labels, not
            analyst decisions.
          </p>
          <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <dt className="text-muted">Fraud flagged</dt>
              <dd className="text-lg font-semibold">{test.caught} of {test.fraud} ({percent(test.recall)})</dd>
            </div>
            <div>
              <dt className="text-muted">Legitimate payments flagged</dt>
              <dd className="text-lg font-semibold">{test.alarms} of {test.legit.toLocaleString('en-GB')}</dd>
            </div>
            <div>
              <dt className="text-muted">Flags that were fraud</dt>
              <dd className="text-lg font-semibold">{percent(test.precision)}</dd>
            </div>
            <div>
              <dt className="text-muted">Review / block score</dt>
              <dd className="text-lg font-semibold">{test.review_at.toFixed(2)} / {test.block_at.toFixed(2)}</dd>
            </div>
          </dl>
          <p className="mt-3 text-xs text-muted">
            The fraud patterns were invented by our own generator, so real results would be much weaker.
          </p>
          <PrecisionRecall curve={test.curve} />
        </>
      )}
    </Card>
  )
}

export default function Dashboard() {
  const { data: s, error } = useApi(getSummary, 5000)
  const [method, setMethod] = useState('qr')

  return (
    <>
      <PageHeader title="Dashboard" subtitle={s?.data_label} />
      <ErrorNote message={error} />
      {s && (
        <>
          <h2 className="mb-2 font-semibold">What the system decided</h2>
          <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label={`Payments checked (${s.by_method.qr} QR, ${s.by_method.transfer} transfer)`} value={s.payments} />
            <Stat label="Approved" value={s.decisions.APPROVE} tone="text-safe" />
            <Stat label="Sent to review" value={s.decisions.REVIEW} tone="text-warn" />
            <Stat label="Blocked" value={s.decisions.BLOCK} tone="text-danger" />
          </div>
          <h2 className="mb-2 font-semibold">What an analyst confirmed</h2>
          <p className="mb-2 text-sm text-muted">
            The system flagged {s.flagged_by_system} payments. Flags are not confirmed fraud.
          </p>
          <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Confirmed fraud" value={s.analyst_confirmed_fraud} tone="text-danger" />
            <Stat label="Cleared as legitimate" value={s.analyst_cleared_legitimate} tone="text-safe" />
            <Stat label="Escalated" value={s.analyst_escalated} />
            <Stat label="Waiting for review" value={s.awaiting_review} tone="text-warn" />
          </div>
        </>
      )}

      <MethodTabs value={method} onChange={setMethod} />
      {/* `key` reloads the results when the method changes. */}
      <TestResults key={method} load={method === 'qr' ? getEvaluation : getTransferEvaluation} />
    </>
  )
}
