import { useState } from 'react'
import Decisions from '../components/Decisions'
import MethodTabs from '../components/MethodTabs'
import PageHeader from '../components/PageHeader'
import TransferPayment from '../components/TransferPayment'
import QrInput from '../components/QrInput'
import QrVerdict from '../components/QrVerdict'
import { Card, ErrorNote } from '../components/ui'
import useApi from '../hooks/useApi'
import { errorMessage, getOptions, submitPayment } from '../services/api'

const INPUT = 'mt-1 w-full rounded-md border border-line bg-white px-3 py-2 text-sm'
const BUTTON = 'rounded-md border border-line bg-white px-3 py-2 text-sm hover:bg-surface disabled:opacity-50'

function defaults(options, payerId, merchantId, amount) {
  const payer = options.payers.find((p) => p.id === payerId) ?? options.payers[0]
  const merchant = options.merchants.find((m) => m.id === merchantId) ?? options.merchants[0]
  return {
    payer_id: payer.id,
    merchant_id: merchant.id,
    beneficiary_id: merchant.accounts[0],
    amount_dzd: amount,
    device_id: payer.devices[0],
    city: payer.city,
  }
}

// A device id the system has never seen (at most 20 characters).
const newDevice = () => `NEW-${Date.now().toString(36)}`

export default function NewPayment() {
  const { data: options, error: loadError } = useApi(getOptions)
  const [edited, setEdited] = useState(null)
  const [results, setResults] = useState([])
  const [scan, setScan] = useState(null)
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
        {!loadError && <p className="text-sm text-muted">Loading…</p>}
      </>
    )
  }

  const form = edited ?? defaults(options, 'P0001', 'M0001', 2500)
  const payer = options.payers.find((p) => p.id === form.payer_id)
  const set = (changes) => setEdited({ ...form, ...changes })
  // A verdict only applies to exactly what was scanned.
  const scanStillMatches =
    scan &&
    Object.entries(scan.fields).every(([name, value]) => String(form[name]) === String(value))

  async function send(payments) {
    setBusy(true)
    setError('')
    setResults([])
    setEdited(payments[payments.length - 1])
    try {
      const done = []
      for (const payment of payments) {
        done.push(await submitPayment({ ...payment, amount_dzd: Number(payment.amount_dzd) }))
        setResults([...done])
      }
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  const example = (payments) => {
    setScan(null)
    send(payments)
  }
  const normal = () => example([defaults(options, 'P0001', 'M0001', 2500)])
  const burst = () => {
    const device_id = newDevice()
    example([300, 450, 250, 600].map((a) => ({ ...defaults(options, 'P0001', 'M0001', a), device_id })))
  }
  const unregistered = () =>
    example([{ ...defaults(options, 'P0002', 'M0001', 2500), beneficiary_id: 'SYN-ALG-8000-01' }])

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
        <span className="text-sm text-muted">Examples:</span>
        <button type="button" className={BUTTON} disabled={busy} onClick={normal}>Normal payment</button>
        <button type="button" className={BUTTON} disabled={busy} onClick={burst}>Burst from a new device</button>
        <button type="button" className={BUTTON} disabled={busy} onClick={unregistered}>Unregistered account</button>
      </div>
      <ErrorNote message={error} />

      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Card title="Payment">
          <QrInput
            city={form.city}
            payerId={form.payer_id}
            onRead={({ check, ...fields }, scanned) => {
              setResults([])
              setError('')
              setScan({ check, fields: { ...fields, ...scanned } })
              setEdited((current) => ({ ...(current ?? form), ...fields }))
            }}
          />
          {scanStillMatches && <QrVerdict check={scan.check} />}
          {scan && !scanStillMatches && (
            <p className="mb-4 text-sm text-muted">Details changed since the scan. Scan again to re-check.</p>
          )}
          <form
            className="grid gap-3 sm:grid-cols-2"
            onSubmit={(e) => {
              e.preventDefault()
              send([form])
            }}
          >
            <label className="text-sm">
              Customer
              <select
                className={INPUT}
                value={form.payer_id}
                onChange={(e) => {
                  const next = options.payers.find((p) => p.id === e.target.value)
                  set({ payer_id: next.id, device_id: next.devices[0], city: next.city })
                }}
              >
                {options.payers.map((p) => (
                  <option key={p.id} value={p.id}>{p.name} ({p.id})</option>
                ))}
              </select>
            </label>
            <label className="text-sm">
              Merchant
              <select
                className={INPUT}
                value={form.merchant_id}
                onChange={(e) => {
                  const next = options.merchants.find((m) => m.id === e.target.value)
                  set({ merchant_id: next.id, beneficiary_id: next.accounts[0] })
                }}
              >
                {options.merchants.map((m) => (
                  <option key={m.id} value={m.id}>{m.name}, {m.city}</option>
                ))}
              </select>
            </label>
            <label className="text-sm">
              Amount (DZD)
              <input
                className={INPUT}
                type="number"
                min="1"
                max="5000000"
                step="1"
                required
                value={form.amount_dzd}
                onChange={(e) => set({ amount_dzd: e.target.value })}
              />
            </label>
            <label className="text-sm">
              Receiving account in the QR
              <input
                className={`${INPUT} font-mono`}
                required
                maxLength={24}
                value={form.beneficiary_id}
                onChange={(e) => set({ beneficiary_id: e.target.value })}
              />
            </label>
            <label className="text-sm">
              Device
              <select className={INPUT} value={form.device_id} onChange={(e) => set({ device_id: e.target.value })}>
                {payer.devices.map((d) => (
                  <option key={d} value={d}>{d} (known)</option>
                ))}
                {!payer.devices.includes(form.device_id) && (
                  <option value={form.device_id}>{form.device_id} (new)</option>
                )}
              </select>
              <button type="button" className="mt-1 text-xs text-accent" onClick={() => set({ device_id: newDevice() })}>
                Use a new device
              </button>
            </label>
            <label className="text-sm">
              City
              <select className={INPUT} value={form.city} onChange={(e) => set({ city: e.target.value })}>
                {options.cities.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </label>
            <button
              type="submit"
              disabled={busy}
              className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-50 sm:col-span-2"
            >
              {busy ? 'Checking…' : 'Check payment'}
            </button>
          </form>
        </Card>

        <Decisions results={results} />
      </div>
    </>
  )
}
