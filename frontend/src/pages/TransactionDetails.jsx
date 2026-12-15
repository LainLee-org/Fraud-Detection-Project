import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, FileText } from 'lucide-react'
import PageHeader from '../components/PageHeader'
import SecurePayment from '../components/SecurePayment'
import { dzd, methodName, time, words } from '../components/format'
import { Land } from '../components/corbel'
import { ErrorNote, PaymentResult } from '../components/ui'
import useApi from '../hooks/useApi'
import { getLog, getPayments } from '../services/api'
import { useI18n } from '../i18n'

function Facts({ rows }) {
  const { t } = useI18n()
  return (
    <dl className="m-0 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {rows.filter(([, v]) => v != null && v !== '').map(([k, v]) => (
        <div key={k} className="cb-well rounded-[14px] px-4 py-2.5">
          <dt className="cb-muted text-xs font-semibold">{t(k)}</dt>
          <dd className="m-0 mt-0.5 break-words text-[14px] font-semibold">{v}</dd>
        </div>
      ))}
    </dl>
  )
}

export default function TransactionDetails() {
  const { t } = useI18n()
  const { id } = useParams()
  const payments = useApi(getPayments, 5000)
  const log = useApi(getLog, 5000)
  const p = payments.data?.find((x) => x.transaction_id === id)
  const history = (log.data ?? []).filter((e) => e.transaction_id === id)

  const back = (
    <Link to="/transactions" className="cb-btn cb-btn-sm"><ArrowLeft size={15} aria-hidden="true" className="rtl:rotate-180" />{t('All transactions')}</Link>
  )

  if (!p) {
    return (
      <>
        <PageHeader title="Transaction Details">{back}</PageHeader>
        <ErrorNote message={payments.error} />
        {payments.data && <p className="cb-muted">{t('No payment with the id {id}.', { id })}</p>}
      </>
    )
  }

  return (
    <>
      <PageHeader title="Transaction Details" subtitle={p.transaction_id}>
        {back}
        <Link to={`/transactions/${id}/report`} className="cb-btn cb-btn-sm"><FileText size={15} aria-hidden="true" />{t('Case report')}</Link>
      </PageHeader>
      <div className="flex flex-col gap-4">
        <Land i={0} className="cb-pane p-5" label="Decision">
          <PaymentResult payment={p} />
        </Land>

        <Land i={1} className="cb-pane grid gap-3 p-5" label="Payment">
          <h2 className="text-[15px] font-semibold">{t('Payment')}</h2>
          <Facts rows={[
            ['Method', t(methodName(p.method))],
            ['Amount', dzd(p.amount_dzd)],
            ['Time', time(p.timestamp.slice(0, 19))],
            ['Customer', p.payer_id],
            ['City', p.city],
            ['Device', p.device_id],
            [p.method === 'qr' ? 'Merchant' : 'Recipient', p.method === 'qr' ? p.merchant_id : p.recipient_name],
            ['Receiving account', p.beneficiary_id],
            ['Status', t(words(p.status))],
            ['Receiving account blocked', t(p.account_blocked ? 'yes' : 'no')],
          ]} />
          {p.payment && <SecurePayment payment={p} onPaid={payments.reload} />}
        </Land>

        {p.report && (
          <Land i={2} className="cb-pane grid gap-3 p-5" label="Customer report">
            <h2 className="text-[15px] font-semibold">{t('Customer report')}</h2>
            <Facts rows={Object.entries(p.report).map(([k, v]) => [words(k), typeof v === 'object' ? JSON.stringify(v) : t(String(v))])} />
          </Land>
        )}

        <Land i={3} className="cb-pane grid gap-3 p-5" label="History">
          <h2 className="text-[15px] font-semibold">{t('Review history')}</h2>
          <ErrorNote message={log.error} />
          <ol className="m-0 grid list-none gap-3 p-0">
            {history.map((e, i) => (
              <li key={i} className="flex gap-3">
                <span className="mt-1.5 h-2 w-2 flex-none rounded-full bg-[var(--cb-primary)]" aria-hidden="true" />
                <span className="grid">
                  <b className="text-[13.5px] font-semibold">{t(words(e.action))} <span className="cb-faint font-normal">{t('by {who}', { who: e.actor })}</span></b>
                  <small className="cb-faint text-xs">{time(e.time)}{e.note ? ` · ${e.note}` : ''}</small>
                </span>
              </li>
            ))}
          </ol>
          {!history.length && <p className="cb-muted text-sm">{t('Nothing recorded yet.')}</p>}
        </Land>
      </div>
    </>
  )
}
