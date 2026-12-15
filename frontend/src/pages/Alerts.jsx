import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'motion/react'
import { ChevronRight, Search } from 'lucide-react'
import PageHeader from '../components/PageHeader'
import { dzd, methodName, time, words } from '../components/format'
import { Count, Land, Segmented } from '../components/corbel'
import { DecisionBadge, ErrorNote } from '../components/ui'
import useApi from '../hooks/useApi'
import { getPayments } from '../services/api'
import { useI18n } from '../i18n'

const FILTERS = [
  { id: 'all', label: 'All alerts' },
  { id: 'REVIEW', label: 'Held for review' },
  { id: 'BLOCK', label: 'Blocked' },
]

const n0 = (n) => Math.round(n).toLocaleString('en-GB')

// An alert is any payment the system did not simply approve. Customer reports count too.
const isAlert = (p) => p.decision !== 'APPROVE' || p.report

export default function Alerts() {
  const { t } = useI18n()
  const { data, error } = useApi(getPayments, 5000)
  const [filter, setFilter] = useState('all')
  const [q, setQ] = useState('')

  const alerts = useMemo(() => (data ?? []).filter(isAlert), [data])
  const shown = alerts.filter((p) => {
    if (filter !== 'all' && p.decision !== filter) return false
    const hay = `${p.transaction_id} ${p.payer_id} ${p.recipient_name ?? ''} ${p.merchant_id ?? ''} ${p.beneficiary_id} ${p.reasons.join(' ')}`.toLowerCase()
    return !q.trim() || hay.includes(q.trim().toLowerCase())
  })
  const count = (d) => alerts.filter((p) => p.decision === d).length
  const reported = alerts.filter((p) => p.report).length

  const stats = [
    { label: 'Alerts raised', value: alerts.length, meta: 'not simply approved', tile: 'cb-tile cb-sky' },
    { label: 'Held for review', value: count('REVIEW'), meta: 'waiting for an analyst' },
    { label: 'Blocked', value: count('BLOCK'), meta: 'refused outright' },
    { label: 'Reported by customers', value: reported, meta: 'after the payment was sent' },
  ]

  return (
    <>
      <PageHeader title="Fraud Alerts" subtitle="Alerts raised before a simulated payment is approved, with the reasons the system gave." />
      <ErrorNote message={error} />
      <div className="flex flex-col gap-4">
        <section aria-label={t('Alert figures')} className="grid grid-cols-2 gap-4 max-sm:gap-2.5 xl:grid-cols-4">
          {stats.map((s, i) => (
            <motion.div
              key={s.label}
              className={`${s.tile ?? 'cb-pane'} grid min-w-0 content-start gap-1.5 rounded-[22px] px-5 py-[18px] max-sm:p-4`}
              initial={{ opacity: 0, y: 26, scale: 0.985 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1], delay: 0.1 + i * 0.07 }}
            >
              <p className="cb-muted text-[12.5px] font-semibold">{t(s.label)}</p>
              <p className="text-[26px] font-semibold leading-[1.1] tracking-[-0.025em]"><Count value={s.value} format={n0} duration={1.1} delay={0.3} /></p>
              <p className="cb-faint truncate text-[12.5px]">{t(s.meta)}</p>
            </motion.div>
          ))}
        </section>

        <div className="flex flex-wrap items-center gap-2.5">
          <Segmented label={t('Alert type')} items={FILTERS.map((f) => ({ ...f, label: t(f.label) }))} value={filter} onChange={setFilter} />
          <label className="relative ml-auto min-w-0 flex-[1_1_220px] sm:max-w-[320px]">
            <span className="sr-only">{t('Search alerts')}</span>
            <Search size={16} className="cb-faint pointer-events-none absolute left-[13px] top-1/2 -translate-y-1/2" aria-hidden="true" />
            <input className="cb-input rounded-full pl-9" placeholder={t('Transaction, customer or reason')} value={q} onChange={(e) => setQ(e.target.value)} />
          </label>
        </div>

        <Land i={3} className="cb-pane overflow-hidden" label="Alerts">
          <ul className="m-0 list-none p-0">
            {shown.map((p, i) => (
              <motion.li
                key={p.transaction_id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: Math.min(i, 10) * 0.035 + 0.1 }}
                className="border-b border-[var(--cb-line)] last:border-b-0"
              >
                <Link to={`/transactions/${p.transaction_id}`} className="cb-row flex items-start gap-4 px-5 py-4 max-sm:px-4">
                  <div className="grid min-w-0 flex-1 gap-1">
                    <p className="flex flex-wrap items-center gap-2">
                      <DecisionBadge decision={p.decision} />
                      <span className="font-semibold">{dzd(p.amount_dzd)}</span>
                      <span className="cb-muted text-[12.5px]">{t(methodName(p.method))} · {p.payer_id} · {time(p.timestamp.slice(0, 19))}</span>
                      {p.report && <span className="rounded bg-warn-soft px-2 py-0.5 text-xs font-semibold text-warn">{t('reported')}</span>}
                    </p>
                    <p className="cb-muted text-[13px]">{t(p.reasons[0] ?? 'No reason recorded.')}</p>
                    <p className="cb-faint text-xs">{t('score {s}', { s: p.score.toFixed(2) })} · {t(words(p.status))} · <span className="font-mono">{p.transaction_id}</span></p>
                  </div>
                  <ChevronRight size={18} className="cb-faint mt-1 flex-none rtl:rotate-180" aria-hidden="true" />
                </Link>
              </motion.li>
            ))}
          </ul>
          {!shown.length && (
            <div className="cb-muted grid place-items-center gap-1.5 px-4 py-14 text-center">
              <b className="font-semibold text-[var(--cb-text)]">{data ? t('No alerts here') : t('Loading alerts')}</b>
              {data && <span>{t('Try another type or clear the search.')}</span>}
            </div>
          )}
        </Land>
      </div>
    </>
  )
}
