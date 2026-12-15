import { Link } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import { dzd, methodName, time, words } from '../components/format'
import { Card, DecisionBadge, ErrorNote } from '../components/ui'
import SecurePayment from '../components/SecurePayment'
import useApi from '../hooks/useApi'
import { getLog, getPayments } from '../services/api'
import { useI18n } from '../i18n'

function Table({ columns, children }) {
  const { t } = useI18n()
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-start text-sm">
        <thead className="text-muted">
          <tr>{columns.map((c) => <th key={c} className="py-2 pe-4 font-medium">{t(c)}</th>)}</tr>
        </thead>
        <tbody className="align-top">{children}</tbody>
      </table>
    </div>
  )
}

const CELL = 'border-t border-line py-2 pe-4'

export default function Transactions() {
  const { t } = useI18n()
  const payments = useApi(getPayments, 5000)
  const log = useApi(getLog, 5000)

  return (
    <>
      <PageHeader title="Transactions" subtitle="Payments checked by the system, and the log of every decision." />
      <ErrorNote message={payments.error || log.error} />

      <Card title="Payments (newest first)" className="mb-4">
        <Table columns={['Time', 'Transaction', 'Method', 'Customer', 'Amount', 'Decision', 'Status', 'Reasons and payment']}>
          {payments.data?.map((p) => (
            <tr key={p.transaction_id}>
              <td className={`${CELL} whitespace-nowrap`}>{time(p.timestamp)}</td>
              <td className={`${CELL} font-mono text-xs`}><Link className="underline" to={`/transactions/${p.transaction_id}`}>{p.transaction_id}</Link></td>
              <td className={CELL}>{t(methodName(p.method))}</td>
              <td className={CELL}>{p.payer_id}</td>
              <td className={`${CELL} whitespace-nowrap`}>{dzd(p.amount_dzd)}</td>
              <td className={CELL}><DecisionBadge decision={p.decision} /></td>
              <td className={CELL}>{t(words(p.status))}</td>
              <td className={`${CELL} min-w-64`}>
                {p.reasons.map(t).join(' ') || '—'}
                <SecurePayment payment={p} />
              </td>
            </tr>
          ))}
        </Table>
      </Card>

      <Card title="Decision log (newest first)">
        <Table columns={['Time', 'Who', 'Action', 'Transaction', 'Note']}>
          {log.data?.slice().reverse().map((e, i, all) => (
            <tr key={all.length - i}>
              <td className={`${CELL} whitespace-nowrap`}>{time(e.time)}</td>
              <td className={CELL}>{e.actor}</td>
              <td className={CELL}>{t(words(e.action))}</td>
              <td className={`${CELL} font-mono text-xs`}>{e.transaction_id}</td>
              <td className={CELL}>{e.note ?? '—'}</td>
            </tr>
          ))}
        </Table>
      </Card>
    </>
  )
}
