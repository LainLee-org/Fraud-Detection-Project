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
  plain: ['text-ink', ''],
  safe: ['text-safe', 'text-safe'],
  warn: ['text-warn', 'text-warn'],
  danger: ['text-danger', 'text-danger'],
}

// The black tile is the headline number; the others carry the decision colour.
function Stat({ label, value, icon: Icon, tone = 'plain', dark = false }) {
  const [iconColor, number] = STAT_TONE[tone]
  return (
    <section className={`animate-rise rounded-3xl p-5 ${dark ? 'bg-ink text-white' : 'bg-card'}`}>
      <Icon className={`h-8 w-8 ${dark ? 'text-white' : iconColor}`} aria-hidden="true" />
      <p className={`mt-4 text-4xl font-semibold ${dark ? '' : number}`}>{value}</p>
      <p className={`mt-1 text-sm ${dark ? 'text-slate-300' : 'text-muted'}`}>{label}</p>
    </section>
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
          <h2 className="mb-3 text-lg font-semibold">What the system decided</h2>
          <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label={`Payments checked (${s.by_method.qr} QR, ${s.by_method.transfer} transfer)`} value={s.payments} icon={ReceiptText} dark />
            <Stat label="Approved" value={s.decisions.APPROVE} tone="safe" icon={CircleCheck} />
            <Stat label="Sent to review" value={s.decisions.REVIEW} tone="warn" icon={Clock} />
            <Stat label="Blocked" value={s.decisions.BLOCK} tone="danger" icon={Ban} />
          </div>
          <h2 className="mb-1 text-lg font-semibold">What an analyst confirmed</h2>
          <p className="mb-3 text-sm text-muted">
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
