import { useState } from 'react'
import {
  ArrowUpRight, Ban, CircleCheck, Clock, Hourglass, ReceiptText, ShieldCheck, TriangleAlert,
} from 'lucide-react'
import MethodTabs from '../components/MethodTabs'
import PageHeader from '../components/PageHeader'
import { Card, ErrorNote } from '../components/ui'
import PrecisionRecall from '../components/PrecisionRecall'
import useApi from '../hooks/useApi'
import { getEvaluation, getSummary, getTransferEvaluation } from '../services/api'

const STAT_TONE = {
  plain: ['border-t-accent', 'text-accent', ''],
  safe: ['border-t-safe', 'text-safe', 'text-safe'],
  warn: ['border-t-warn', 'text-warn', 'text-warn'],
  danger: ['border-t-danger', 'text-danger', 'text-danger'],
}

function Stat({ label, value, icon: Icon, tone = 'plain' }) {
  const [edge, iconColor, number] = STAT_TONE[tone]
  return (
    <Card className={`animate-rise border-t-4 ${edge}`}>
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm text-muted">{label}</p>
        <Icon className={`h-6 w-6 shrink-0 ${iconColor}`} aria-hidden="true" />
      </div>
      <p className={`mt-1 text-4xl font-semibold ${number}`}>{value}</p>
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
            <Stat label={`Payments checked (${s.by_method.qr} QR, ${s.by_method.transfer} transfer)`} value={s.payments} icon={ReceiptText} />
            <Stat label="Approved" value={s.decisions.APPROVE} tone="safe" icon={CircleCheck} />
            <Stat label="Sent to review" value={s.decisions.REVIEW} tone="warn" icon={Clock} />
            <Stat label="Blocked" value={s.decisions.BLOCK} tone="danger" icon={Ban} />
          </div>
          <h2 className="mb-2 font-semibold">What an analyst confirmed</h2>
          <p className="mb-2 text-sm text-muted">
            The system flagged {s.flagged_by_system} payments. Flags are not confirmed fraud.
          </p>
          <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Confirmed fraud" value={s.analyst_confirmed_fraud} tone="danger" icon={TriangleAlert} />
            <Stat label="Cleared as legitimate" value={s.analyst_cleared_legitimate} tone="safe" icon={ShieldCheck} />
            <Stat label="Escalated" value={s.analyst_escalated} icon={ArrowUpRight} />
            <Stat label="Waiting for review" value={s.awaiting_review} tone="warn" icon={Hourglass} />
          </div>
        </>
      )}

      <MethodTabs value={method} onChange={setMethod} />
      {/* `key` reloads the results when the method changes. */}
      <TestResults key={method} load={method === 'qr' ? getEvaluation : getTransferEvaluation} />
    </>
  )
}
