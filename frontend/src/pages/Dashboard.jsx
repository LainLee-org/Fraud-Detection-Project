import { useMemo, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight } from 'lucide-react'
import PageHeader from '../components/PageHeader'
import PrecisionRecall from '../components/PrecisionRecall'
import { ErrorNote } from '../components/ui'
import { Count, InfoDot, Land, Segmented } from '../components/corbel'
import {
  Donut, Equaliser, Gauge, Heatmap, KpiTile, MiniBars, MiniRing, RiskChart, Spark,
} from '../components/DashboardCharts'
import useApi from '../hooks/useApi'
import { useI18n } from '../i18n'
import { getEvaluation, getPayments, getSummary, getTransferEvaluation } from '../services/api'

const SCOPES = [
  { id: 'all', label: 'Overview' },
  { id: 'qr', label: 'QR' },
  { id: 'transfer', label: 'Transfer' },
]

const percent = (x) => `${(x * 100).toFixed(1)}%`
const n0 = (n) => Math.round(n).toLocaleString('en-GB')

// Weekday (Mon first) by part of the day (four 8 and 4 hour blocks), as the heatmap wants it.
function timeGrid(payments) {
  const grid = Array.from({ length: 4 }, () => Array(7).fill(0))
  payments.forEach((p) => {
    const d = new Date(p.timestamp)
    if (Number.isNaN(d.getTime())) return
    const part = d.getHours() < 8 ? 0 : d.getHours() < 12 ? 1 : d.getHours() < 16 ? 2 : 3
    grid[part][(d.getDay() + 6) % 7] += 1
  })
  return grid
}

function Facts({ s }) {
  const { t } = useI18n()
  const rows = [
    ['Confirmed fraud', s.analyst_confirmed_fraud],
    ['Cleared as legitimate', s.analyst_cleared_legitimate],
    ['Escalated', s.analyst_escalated],
    ['Waiting for review', s.awaiting_review],
  ]
  return (
    <>
      <header className="mb-3.5 flex min-h-8 items-center">
        <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">
          {t('What an analyst confirmed')} <InfoDot text={t('The system flagged {n} payments. Flags are not confirmed fraud.', { n: s.flagged_by_system })} />
        </h2>
      </header>
      <dl className="m-0 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {rows.map(([label, value]) => (
          <div key={label} className="cb-well rounded-[16px] px-4 py-3">
            <dt className="cb-muted text-[12.5px] font-semibold">{t(label)}</dt>
            <dd className="m-0 mt-1 text-[26px] font-semibold leading-[1.1] tracking-[-0.025em]">
              <Count value={value} format={n0} duration={1.1} delay={0.5} />
            </dd>
          </div>
        ))}
      </dl>
    </>
  )
}

const minutes = (m) => (m == null ? '–' : m < 90 ? `${Math.round(m)} min` : `${(m / 60).toFixed(1)} h`)
const share = (x) => (x == null ? '–' : percent(x))
const dzd = (n) => `${n0(n)} DZD`

// One line of advice per kind. The server sends the numbers, the page words them.
const ACTION_TEXT = {
  few: ['Only {decided} cases are decided. Decide at least {needed} before trusting these shares.', 'wait'],
  retune: ['Review the “{name}” signal: {cleared} of {decided} decided flags were honest customers.', 'act'],
  keep: ['Keep the “{name}” signal: {confirmed} of {decided} decided flags were fraud.', 'good'],
  place: ['Many wrong flags in {name}: {cleared} of {decided} decided flags were honest. Check the rules for that city.', 'act'],
  queue: ['The oldest case has waited {minutes} minutes. Decide it first.', 'act'],
}
const ACTION_STYLE = { act: 'bg-[#fdf0e1]', good: 'bg-[#e4f4e8]', wait: 'bg-white/60' }

function Table({ title, rows, nameLabel }) {
  const { t } = useI18n()
  return (
    <div className="min-w-0">
      <h3 className="mb-2 text-sm font-semibold">{title}</h3>
      {rows.length === 0 ? (
        <p className="cb-muted text-[13px]">{t('No flagged payments yet.')}</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="cb-muted">
              <tr>
                <th className="py-1.5 pr-3 font-semibold">{nameLabel}</th>
                <th className="px-3 py-1.5 font-semibold">{t('Flagged')}</th>
                <th className="px-3 py-1.5 font-semibold">{t('Decided')}</th>
                <th className="px-3 py-1.5 font-semibold">{t('Confirmed fraud')}</th>
                <th className="px-3 py-1.5 font-semibold">{t('Cleared as legitimate')}</th>
                <th className="py-1.5 pl-3 font-semibold">{t('Cleared share')}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.name || r.signal} className="border-t border-[var(--cb-line-2)]">
                  <td className="py-2 pr-3 font-medium">{t(r.name || r.signal)}</td>
                  <td className="px-3 py-2">{r.flagged}</td>
                  <td className="px-3 py-2">{r.decided}</td>
                  <td className="px-3 py-2">{r.confirmed}</td>
                  <td className="px-3 py-2">{r.cleared}</td>
                  <td className="py-2 pl-3">{r.decided ? share(r.cleared_share) : t('not decided yet')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

/** What the analysts' decisions say about the flags. Only analyst decisions count as truth. */
function Kpis({ k }) {
  const { t } = useI18n()
  const tiles = [
    ['Payments flagged by the system', share(k.flag_rate), 'Share of all payments held or blocked.'],
    ['Flags cleared as legitimate', share(k.cleared_share), 'Among decided cases: honest customers who were stopped.'],
    ['Flags confirmed as fraud', share(k.confirmed_share), 'Among decided cases: flags an analyst confirmed.'],
    ['Oldest case waiting', minutes(k.oldest_waiting_minutes), 'How long the longest-waiting case has been open.'],
    ['Median time to decision', minutes(k.median_minutes_to_decision), 'From the flag to the analyst’s decision.'],
  ]
  const money = [
    ['Amount held or blocked', k.money_dzd.flagged, 'All flagged payments, decided or not.'],
    ['Confirmed as fraud', k.money_dzd.confirmed_fraud, 'Money an analyst confirmed was fraud.'],
    ['Delayed for honest customers', k.money_dzd.cleared, 'Money in flags an analyst cleared as legitimate.'],
    ['Still waiting for a decision', k.money_dzd.waiting, 'Money in cases nobody has decided yet.'],
  ]
  return (
    <>
      <header className="mb-3.5 flex min-h-8 items-center">
        <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">
          {t('Analyst KPIs')} <InfoDot text={t('Based on {n} decided cases. Few decisions means the shares can change a lot.', { n: k.decided })} />
        </h2>
      </header>

      <h3 className="mb-2 text-sm font-semibold">{t('What to do next')}</h3>
      <ul className="m-0 mb-4 grid list-none gap-2 p-0">
        {k.actions.length === 0 && (
          <li className="rounded-[14px] bg-white/60 px-4 py-2.5 text-[13px]">{t('Nothing needs attention right now.')}</li>
        )}
        {k.actions.map((a) => {
          const [text, style] = ACTION_TEXT[a.kind]
          return (
            <li key={a.kind + (a.name || '')} className={`rounded-[14px] px-4 py-2.5 text-[13px] ${ACTION_STYLE[style]}`}>
              {t(text, { ...a, name: a.name ? t(a.name) : '' })}
            </li>
          )
        })}
      </ul>

      <dl className="m-0 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {tiles.map(([label, value, hint]) => (
          <div key={label} className="cb-well rounded-[16px] px-4 py-3" title={t(hint)}>
            <dt className="cb-muted text-[12.5px] font-semibold">{t(label)}</dt>
            <dd className="m-0 mt-1 text-[26px] font-semibold leading-[1.1] tracking-[-0.025em]">{value}</dd>
          </div>
        ))}
      </dl>

      <h3 className="mb-2 mt-5 text-sm font-semibold">{t('Money')}</h3>
      <dl className="m-0 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {money.map(([label, value, hint]) => (
          <div key={label} className="cb-well rounded-[16px] px-4 py-3" title={t(hint)}>
            <dt className="cb-muted text-[12.5px] font-semibold">{t(label)}</dt>
            <dd className="m-0 mt-1 text-xl font-semibold tracking-[-0.02em]">{dzd(value)}</dd>
          </div>
        ))}
      </dl>

      <div className="mt-5 grid gap-6 lg:grid-cols-2">
        <Table title={t('Which signals led to wrong flags')} rows={k.signals} nameLabel={t('Signal')} />
        <Table title={t('Where flags come from: payment method')} rows={k.by_method.map((r) => ({ ...r, name: r.name === 'qr' ? 'QR' : 'Transfer' }))} nameLabel={t('Method')} />
      </div>
      <div className="mt-5">
        <Table title={t('Where flags come from: city')} rows={k.by_city} nameLabel={t('City')} />
      </div>
      <p className="cb-faint mt-3 text-[12.5px]">
        {t('A signal with a high cleared share often stops honest customers. Review it before the next demo or release.')}
      </p>
    </>
  )
}

export default function Dashboard() {
  const { t } = useI18n()
  const navigate = useNavigate()
  const [scope, setScope] = useState('all')
  const summary = useApi(getSummary, 5000)
  const payments = useApi(getPayments, 5000)
  const test = useApi(scope === 'transfer' ? getTransferEvaluation : getEvaluation)

  const view = useMemo(() => {
    const all = (payments.data ?? []).filter((p) => scope === 'all' || p.method === scope)
    const chrono = all.slice().reverse() // the API lists newest first
    const count = (d) => all.filter((p) => p.decision === d).length
    const total = all.length
    const approve = count('APPROVE')
    const review = count('REVIEW')
    const block = count('BLOCK')
    // Running total of approvals over the last eight payments, for the little line.
    const last8 = chrono.slice(-8)
    let run = 0
    const approvals = last8.map((p) => (run += p.decision === 'APPROVE' ? 1 : 0))
    return {
      total, approve, review, block,
      recent: chrono.slice(-12),
      approvals,
      scores: chrono.slice(-10).map((p) => p.score),
      grid: timeGrid(all),
      qr: all.filter((p) => p.method === 'qr').length,
      transfer: all.filter((p) => p.method === 'transfer').length,
    }
  }, [payments.data, scope])

  const ev = test.data
  const note = ev
    ? [t('{a} of {b} test fraud cases flagged', { a: ev.caught, b: ev.fraud }), t('{p} of the flags were fraud. Test labels from our own generator, not analyst decisions.', { p: percent(ev.precision) })]
    : [t('Model test results'), t('Loading the test on payments the model was not trained on.')]

  return (
    <>
      <PageHeader title="Dashboard" />
      <ErrorNote message={payments.error || summary.error} />

      <div className="flex flex-col gap-4">
        <motion.div className="flex flex-wrap items-center justify-between gap-2.5" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, delay: 0.15 }}>
          <Segmented label={t('Payment method')} items={SCOPES.map((s) => ({ ...s, label: t(s.label) }))} value={scope} onChange={setScope} />
          <p className="cb-faint text-[12.5px] max-md:hidden">
            {t(summary.data?.data_label ?? 'Synthetic payments, simulated decisions')}
          </p>
          <div className="flex gap-2">
            <button type="button" className="cb-btn" onClick={() => navigate('/transactions')}>{t('Transactions')}</button>
            <button type="button" className="cb-btn cb-btn-ink" onClick={() => navigate('/reviews')}>{t('Review queue')}</button>
          </div>
        </motion.div>

        <div className="@container">
          <div className="grid grid-cols-12 gap-4 max-sm:gap-3">
            <section aria-label={t('Key figures')} className="col-span-12 grid grid-cols-2 gap-4 max-sm:gap-2.5 @[760px]:grid-cols-4">
              <KpiTile
                i={0} tone="sky" label="Payments checked" tip="Every payment the system has scored, in the method chosen above."
                value={view.total} more="See transactions" onMore={() => navigate('/transactions')}
                meta={scope === 'all' ? t('{n} QR · {m} transfer', { n: view.qr, m: view.transfer }) : t('in this method')}
              >
                <MiniBars values={[view.approve, view.review, view.block]} />
              </KpiTile>
              <KpiTile
                i={1} tone="green" label="Approved" tip="Paid straight away, no warning signs found."
                value={view.approve} more="See transactions" onMore={() => navigate('/transactions')}
                meta={view.total ? t('{p} of payments', { p: percent(view.approve / view.total) }) : t('no payments yet')}
              >
                <Spark values={view.approvals} />
              </KpiTile>
              <KpiTile
                i={2} tone="lemon" label="Sent to review" tip="Held until a bank analyst decides."
                value={view.review} more="Open review queue" onMore={() => navigate('/reviews')}
                meta={view.total ? t('{p} of payments', { p: percent(view.review / view.total) }) : t('no payments yet')}
              >
                <MiniRing share={view.total ? view.review / view.total : 0} />
              </KpiTile>
              <KpiTile
                i={3} tone="coral" label="Blocked" tip="Refused, and can never be paid."
                value={view.block} more="See transactions" onMore={() => navigate('/transactions')}
                meta={view.total ? t('{p} of payments', { p: percent(view.block / view.total) }) : t('no payments yet')}
              >
                <Equaliser values={view.scores.length ? view.scores : [0]} />
              </KpiTile>
            </section>

            <Land i={1} className="cb-ocean col-span-12 flex flex-col p-5 max-sm:p-4 @[700px]:grid @[700px]:grid-cols-2 @[700px]:items-center @[700px]:gap-x-6 @[1100px]:col-span-4 @[1100px]:flex" label="Fraud caught in testing">
              <header className="mb-3.5 flex min-h-8 items-center @[700px]:col-span-2">
                <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">
                  {t('Fraud caught in testing')} <InfoDot text={t('Share of the fraud in held-out test payments that the rules and model together flagged.')} />
                </h2>
              </header>
              <Gauge score={ev ? Math.round(ev.recall * 100) : 0} caption={t('Fraud caught in testing')} />
              <div className="flex flex-col @[1100px]:contents">
                <AnimatePresence mode="wait" initial={false}>
                  <motion.div
                    key={note[0]}
                    className="mt-4 grid gap-1"
                    aria-live="polite"
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6, transition: { duration: 0.2 } }}
                    transition={{ duration: 0.5 }}
                  >
                    <h3 className="text-sm font-semibold">{note[0]}</h3>
                    <p className="cb-muted text-[12.5px]">{note[1]}</p>
                  </motion.div>
                </AnimatePresence>
                <a href="#test-results" className="mt-auto inline-flex items-center gap-1.5 self-start pt-3.5 text-[12.5px] font-semibold underline decoration-[var(--cb-line-2)] underline-offset-[3px] hover:decoration-current">
                  {t('See the test results')} <ArrowRight size={14} aria-hidden="true" />
                </a>
              </div>
            </Land>

            <Land i={2} className="cb-pane col-span-12 p-5 max-sm:p-4 @[1100px]:col-span-8" label="Recent payments by risk">
              <RiskChart recent={view.recent} reviewAt={ev?.review_at} blockAt={ev?.block_at} />
            </Land>

            <Land i={3} className="cb-pane col-span-12 p-5 max-sm:p-4 @[1100px]:col-span-7" label="Payments by time">
              <Heatmap key={scope} grid={view.grid} />
            </Land>

            <Land i={4} className="cb-pane col-span-12 p-5 max-sm:p-4 @[1100px]:col-span-5" label="Decisions">
              <Donut
                title="Decisions" tip="How the checked payments were decided."
                parts={[
                  { label: 'Approved', value: view.approve, color: '#16a34a' },
                  { label: 'Review', value: view.review },
                  { label: 'Blocked', value: view.block },
                ]}
              />
            </Land>

            {summary.data && (
              <Land i={5} className="cb-pane col-span-12 p-5 max-sm:p-4" label="What an analyst confirmed">
                <Facts s={summary.data} />
              </Land>
            )}

            {summary.data?.kpis && (
              <Land i={6} className="cb-pane col-span-12 p-5 max-sm:p-4" label="Analyst KPIs">
                <Kpis k={summary.data.kpis} />
              </Land>
            )}

            <Land i={7} className="cb-pane col-span-12 p-5 max-sm:p-4" label="Model test results">
              <section id="test-results">
                <header className="mb-3.5 flex min-h-8 items-center">
                  <h2 className="text-[15px] font-semibold">{t('Model test results (synthetic data)')}</h2>
                </header>
                <ErrorNote message={test.error} />
                {ev && (
                  <>
                    <p className="cb-muted mb-3 text-[13px]">
                      {t('Rules and {model} together, on {n} later payments ({start} to {end}) that were not used for training. The fraud patterns were invented by our own generator, so real results would be much weaker.', { model: ev.model, n: ev.payments.toLocaleString('en-GB'), start: ev.start, end: ev.end })}
                    </p>
                    <dl className="m-0 mb-2 grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
                      {[
                        ['Fraud flagged', t('{a} of {b} ({p})', { a: ev.caught, b: ev.fraud, p: percent(ev.recall) })],
                        ['Legitimate payments flagged', t('{a} of {b} ({p})', { a: ev.alarms, b: ev.legit.toLocaleString('en-GB'), p: percent(ev.alarms / ev.legit) })],
                        ['Flags that were fraud', percent(ev.precision)],
                        ['Review / block score', `${ev.review_at.toFixed(2)} / ${ev.block_at.toFixed(2)}`],
                      ].map(([k, v]) => (
                        <div key={k} className="cb-well rounded-[16px] px-4 py-3">
                          <dt className="cb-muted text-[12.5px] font-semibold">{t(k)}</dt>
                          <dd className="m-0 mt-1 text-lg font-semibold">{v}</dd>
                        </div>
                      ))}
                    </dl>
                    <PrecisionRecall curve={ev.curve} />
                  </>
                )}
              </section>
            </Land>
          </div>
        </div>
      </div>
    </>
  )
}
