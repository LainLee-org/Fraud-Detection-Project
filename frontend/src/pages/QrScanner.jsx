import { useState } from 'react'
import Decisions from '../components/Decisions'
import MethodTabs from '../components/MethodTabs'
import PageHeader from '../components/PageHeader'
import TransferPayment from '../components/TransferPayment'
import QrInput from '../components/QrInput'
import QrVerdict from '../components/QrVerdict'
import Steps from '../components/Steps'
import { Card, ErrorNote } from '../components/ui'
import { dzd } from '../components/format'
import useApi from '../hooks/useApi'
import { errorMessage, getOptions, submitPayment } from '../services/api'
import { useI18n } from '../i18n'

const INPUT = 'mt-1 w-full rounded-[14px] border border-line bg-white px-3 py-2 text-sm'
const BUTTON = 'rounded-full border border-line bg-white px-3 py-2 text-sm hover:bg-surface disabled:opacity-50'

// A device id the system has never seen (at most 20 characters).
const newDevice = () => `NEW-${Date.now().toString(36)}`

// Who is paying and from where. A real app knows this from the login and the phone.
function customer(options, payerId) {
  const payer = options.payers.find((p) => p.id === payerId) ?? options.payers[0]
  return { payer_id: payer.id, device_id: payer.devices[0], city: payer.city }
}

function destination(options, merchantId, amount) {
  const merchant = options.merchants.find((m) => m.id === merchantId) ?? options.merchants[0]
  return { merchant_id: merchant.id, beneficiary_id: merchant.accounts[0], amount_dzd: amount }
}

export default function NewPayment() {
  const { t } = useI18n()
  const { data: options, error: loadError } = useApi(getOptions)
  const [chosen, setChosen] = useState(null)
  const [payment, setPayment] = useState(null)
  const [results, setResults] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [method, setMethod] = useState('qr')

  const header = (
    <PageHeader
      title="New Payment"
      subtitle="Check where the money is going, check the payment, then pay it safely. No money moves."
    />
  )
  if (!options) {
    return (
      <>
        {header}
        <ErrorNote message={loadError} />
        {!loadError && <p className="text-sm text-muted">{t('Loading…')}</p>}
      </>
    )
  }

  const controls = chosen ?? customer(options, 'P0001')
  const payer = options.payers.find((p) => p.id === controls.payer_id)
  const set = (changes) => {
    setChosen({ ...controls, ...changes })
    setResults([])
  }
  // A scan was checked for one customer in one city, so it does not carry over to another.
  const current =
    payment && payment.payer_id === controls.payer_id && payment.city === controls.city
      ? payment
      : null
  const merchant = current && options.merchants.find((m) => m.id === current.merchant_id)

  async function send(payments) {
    setBusy(true)
    setError('')
    setResults([])
    try {
      const done = []
      for (const item of payments) {
        done.push(await submitPayment({ ...item, amount_dzd: Number(item.amount_dzd) }))
        setResults([...done])
      }
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  // Examples stand in for a scan, so they can show situations no sample code covers.
  const example = (who, payments) => {
    const last = payments[payments.length - 1]
    setChosen(who)
    setPayment({ ...last, amountFixed: true, check: null, payer_id: who.payer_id, city: who.city })
    send(payments.map((p) => ({ ...p, ...who })))
  }
  const normal = () =>
    example(customer(options, 'P0001'), [destination(options, 'M0001', 2500)])
  const burst = () =>
    example(
      { ...customer(options, 'P0001'), device_id: newDevice() },
      [300, 450, 250, 600].map((amount) => destination(options, 'M0001', amount)),
    )
  const unregistered = () =>
    example(customer(options, 'P0002'), [
      { ...destination(options, 'M0001', 2500), beneficiary_id: 'SYN-ALG-8000-01' },
    ])

  const tabs = <MethodTabs value={method} onChange={setMethod} />
  if (method === 'transfer') {
    return (
      <>
        {header}
        {tabs}
        {options.transfer ? (
          <TransferPayment options={options} />
        ) : (
          <ErrorNote message="Transfer data or model missing. Run scripts/generate_transfers.py, then scripts/train_transfers.py." />
        )}
      </>
    )
  }

  return (
    <>
      {header}
      {tabs}
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <span className="text-sm text-muted">{t('Examples:')}</span>
        <button type="button" className={BUTTON} disabled={busy} onClick={normal}>{t('Normal payment')}</button>
        <button type="button" className={BUTTON} disabled={busy} onClick={burst}>{t('Burst from a new device')}</button>
        <button type="button" className={BUTTON} disabled={busy} onClick={unregistered}>{t('Unregistered account')}</button>
      </div>
      <ErrorNote message={error} />
      <Steps check={current?.check} results={results} />

      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Card title="Scan to pay">
          <QrInput
            city={controls.city}
            payerId={controls.payer_id}
            onRead={({ check, ...fields }, scanned) => {
              setResults([])
              setError('')
              setPayment({
                ...fields,
                amount_dzd: fields.amount_dzd ?? '',
                amountFixed: fields.amount_dzd !== undefined,
                check,
                ...scanned,
              })
            }}
          />

          {!current && (
            <p className="mb-4 text-sm text-muted">
              {payment
                ? t('The customer or city changed. Scan again to check the code.')
                : t("Scan the shop's QR code to start.")}
            </p>
          )}

          {current && (
            <form
              onSubmit={(e) => {
                e.preventDefault()
                send([{
                  merchant_id: current.merchant_id,
                  beneficiary_id: current.beneficiary_id,
                  amount_dzd: current.amount_dzd,
                  ...controls,
                }])
              }}
            >
              {current.check && <QrVerdict check={current.check} />}
              <dl className="mb-3 grid gap-3 rounded-[18px] bg-surface p-3 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-muted">{t('Merchant')}</dt>
                  <dd className="font-medium">{merchant?.name}, {merchant?.city}</dd>
                </div>
                <div>
                  <dt className="text-muted">{t('Receiving account')}</dt>
                  <dd className="font-mono">{current.beneficiary_id}</dd>
                </div>
                {current.amountFixed && (
                  <div>
                    <dt className="text-muted">{t('Amount')}</dt>
                    <dd className="text-lg font-semibold">{dzd(Number(current.amount_dzd))}</dd>
                  </div>
                )}
              </dl>
              {!current.amountFixed && (
                <label className="mb-3 block text-sm">
                  {t('Amount (DZD)')}
                  <input
                    className={INPUT}
                    type="number"
                    min="1"
                    max="5000000"
                    step="1"
                    required
                    value={current.amount_dzd}
                    onChange={(e) => {
                      setPayment({ ...current, amount_dzd: e.target.value })
                      setResults([])
                    }}
                  />
                </label>
              )}
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-full bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
              >
                {busy ? t('Checking…') : t('Check payment')}
              </button>
            </form>
          )}

          <details className="mt-4 border-t border-line pt-3">
            <summary className="cursor-pointer text-sm text-muted">
              {t('Demo controls: {name}, {known} device, {city}', { name: payer.name, known: t(payer.devices.includes(controls.device_id) ? 'known' : 'new'), city: controls.city })}
            </summary>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <label className="text-sm sm:col-span-2">
                {t('Customer')}
                <select
                  className={INPUT}
                  value={controls.payer_id}
                  onChange={(e) => set(customer(options, e.target.value))}
                >
                  {options.payers.map((p) => (
                    <option key={p.id} value={p.id}>{p.name} ({p.id})</option>
                  ))}
                </select>
              </label>
              <label className="text-sm">
                {t('Device')}
                <select className={INPUT} value={controls.device_id} onChange={(e) => set({ device_id: e.target.value })}>
                  {payer.devices.map((d) => (
                    <option key={d} value={d}>{t('{d} (known)', { d })}</option>
                  ))}
                  {!payer.devices.includes(controls.device_id) && (
                    <option value={controls.device_id}>{t('{d} (new)', { d: controls.device_id })}</option>
                  )}
                </select>
                <button type="button" className="mt-1 text-xs text-accent" onClick={() => set({ device_id: newDevice() })}>
                  {t('Use a new device')}
                </button>
              </label>
              <label className="text-sm">
                {t('City')}
                <select className={INPUT} value={controls.city} onChange={(e) => set({ city: e.target.value })}>
                  {options.cities.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
            </div>
          </details>
        </Card>

        <Decisions
          results={results}
          onUpdate={(next) => setResults((all) => all.map((r) => (r.transaction_id === next.transaction_id ? next : r)))}
        />
      </div>
    </>
  )
}
