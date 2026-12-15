import { useCallback } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Download, Printer } from 'lucide-react'
import { ErrorNote } from '../components/ui'
import useApi from '../hooks/useApi'
import { useI18n } from '../i18n'
import { getCaseReport } from '../services/api'

// The record itself is always in English, so it reads the same in any language.
const dzd = (n) => `${n.toLocaleString('en-GB')} DZD`
const when = (iso) => iso.replace('T', ' ')
const words = (code) => code.replaceAll('_', ' ').toLowerCase()

function Section({ title, children }) {
  return (
    <section className="mt-6 break-inside-avoid">
      <h2 className="mb-2 border-b border-neutral-300 pb-1 text-[15px] font-semibold">{title}</h2>
      {children}
    </section>
  )
}

function Rows({ rows }) {
  const shown = rows.filter(([, v]) => v != null && v !== '')
  if (!shown.length) return <p className="text-sm text-neutral-500">None recorded.</p>
  return (
    <dl className="m-0 grid grid-cols-[11rem_1fr] gap-x-4 gap-y-1 text-[13.5px]">
      {shown.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-neutral-500">{k}</dt>
          <dd className="m-0 break-words font-medium">{String(v)}</dd>
        </div>
      ))}
    </dl>
  )
}

function download(report) {
  const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = `${report.report_id}.json`
  link.click()
  URL.revokeObjectURL(link.href)
}

export default function CaseReport() {
  const { t } = useI18n()
  const { id } = useParams()
  const load = useCallback(() => getCaseReport(id), [id])
  const { data: r, error } = useApi(load)

  return (
    <div className="min-h-screen bg-[#eef0f1] px-4 py-6 print:bg-white print:p-0">
      <div className="mx-auto mb-4 flex max-w-3xl flex-wrap items-center gap-2 print:hidden">
        <Link to={`/transactions/${id}`} className="cb-btn cb-btn-sm">
          <ArrowLeft size={15} aria-hidden="true" className="rtl:rotate-180" />{t('Back')}
        </Link>
        {r && (
          <>
            <button type="button" className="cb-btn cb-btn-sm" onClick={() => window.print()}>
              <Printer size={15} aria-hidden="true" />{t('Print or save as PDF')}
            </button>
            <button type="button" className="cb-btn cb-btn-sm" onClick={() => download(r)}>
              <Download size={15} aria-hidden="true" />{t('Download JSON')}
            </button>
          </>
        )}
      </div>
      <ErrorNote message={error} />
      {r && (
        <article dir="ltr" lang="en" className="mx-auto max-w-3xl rounded-2xl bg-white p-8 text-left text-neutral-900 shadow-sm print:rounded-none print:p-0 print:shadow-none">
          <header>
            <p className="text-xs font-semibold uppercase tracking-wide text-neutral-500">Sentinel Finance · Case report</p>
            <h1 className="mt-1 text-2xl font-semibold">{r.report_id}</h1>
            <p className="mt-1 text-sm text-neutral-600">Generated {when(r.generated_at)}</p>
            <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-[13px] text-amber-900">{r.data_label}</p>
          </header>

          <Section title="1. The payment">
            <Rows rows={[
              ['Transaction', r.payment.transaction_id],
              ['Method', r.payment.method === 'qr' ? 'QR payment' : 'Account transfer'],
              ['Amount', dzd(r.payment.amount_dzd)],
              ['Time', when(r.payment.timestamp)],
              ['City', r.payment.city],
              ['Receiving account', r.payment.beneficiary_account],
              ['Recipient name typed', r.payment.recipient_name_typed],
              ['Customer', r.payment.payer && `${r.payment.payer.name} (${r.payment.payer.id}), home city ${r.payment.payer.home_city}, account opened ${r.payment.payer.account_created}`],
              ['Shop', r.payment.merchant && `${r.payment.merchant.name} (${r.payment.merchant.id}), ${r.payment.merchant.city}, ${r.payment.merchant.category}, registration ${r.payment.merchant.verification_status}`],
              ['Device', r.payment.device && `${r.payment.device.id} (${words(r.payment.device.type)})`],
            ]} />
          </Section>

          <Section title="2. What the system decided">
            <Rows rows={[
              ['Decision', r.decision.decision],
              ['Current status', words(r.decision.status)],
              ['Model score', r.decision.score],
              ['Review above / block above', r.decision.thresholds && `${r.decision.thresholds.review_at} / ${r.decision.thresholds.block_at}`],
              ['Decided at', when(r.decision.decided_at)],
            ]} />
            <h3 className="mb-1 mt-3 text-sm font-semibold">Reasons</h3>
            {r.decision.reasons.length ? (
              <ul className="m-0 list-disc pl-5 text-[13.5px]">{r.decision.reasons.map((x) => <li key={x}>{x}</li>)}</ul>
            ) : <p className="text-sm text-neutral-500">No reasons recorded (nothing was flagged).</p>}
          </Section>

          {r.qr_check && (
            <Section title="3. QR scan check">
              <Rows rows={[
                ['Result', r.qr_check.verdict],
                ['Format valid', r.qr_check.format_valid == null ? null : r.qr_check.format_valid ? 'yes' : 'no'],
                ['Signature valid', r.qr_check.signature_valid == null ? null : r.qr_check.signature_valid ? 'yes' : 'no'],
                ['Read from', r.qr_check.read_from],
                ['QR content', r.qr_check.qr_text],
              ]} />
            </Section>
          )}

          <Section title="4. Customer report">
            <Rows rows={r.customer_report ? [['Reason', r.customer_report.reason], ['Note', r.customer_report.note]] : []} />
          </Section>

          <Section title="5. Analyst decisions">
            {r.analyst_reviews.length ? r.analyst_reviews.map((a) => (
              <Rows key={a.time} rows={[['Analyst', a.analyst], ['Verdict', words(a.verdict)], ['Note', a.note], ['Time', when(a.time)]]} />
            )) : <p className="text-sm text-neutral-500">No analyst has decided this case.</p>}
            {r.account_block && (
              <div className="mt-2"><Rows rows={[['Account blocked', r.account_block.account], ['By', r.account_block.analyst], ['At', when(r.account_block.time)]]} /></div>
            )}
          </Section>

          <Section title="6. Payment outcome">
            <Rows rows={r.payment_outcome ? [
              ['Status', words(r.payment_outcome.status)],
              ['Debited', r.payment_outcome.debited_dzd != null && dzd(r.payment_outcome.debited_dzd)],
              ['Received', r.payment_outcome.received_dzd != null && dzd(r.payment_outcome.received_dzd)],
            ] : []} />
            {!r.payment_outcome && <p className="text-sm text-neutral-500">The payment was not released.</p>}
          </Section>

          <Section title="7. Timeline">
            <ol className="m-0 grid list-none gap-1.5 p-0 text-[13.5px]">
              {r.timeline.map((e, i) => (
                <li key={i}><span className="font-mono text-xs text-neutral-500">{when(e.time)}</span> · <b>{words(e.action)}</b> by {e.actor}{e.note ? ` · ${e.note}` : ''}</li>
              ))}
            </ol>
          </Section>

          <Section title="8. Integrity">
            <Rows rows={[['Algorithm', r.fingerprint.algorithm], ['Covers', r.fingerprint.covers]]} />
            <p className="mt-2 break-all rounded-lg bg-neutral-100 px-3 py-2 font-mono text-xs">{r.fingerprint.value}</p>
          </Section>

          <Section title="Notes and limits">
            <ul className="m-0 list-disc pl-5 text-[13px] text-neutral-700">{r.notes.map((n) => <li key={n}>{n}</li>)}</ul>
          </Section>
        </article>
      )}
    </div>
  )
}
