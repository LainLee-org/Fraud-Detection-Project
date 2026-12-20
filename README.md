# Sentinel PayGuard

Fraud detection for instant QR payments, extended to account transfers, built for the C1 challenge of the BankTech AI & Deep Tech
Hackathon. Each **simulated** payment gets one of three decisions, **approve, review or block**, with
reasons. An analyst works the review queue and records what each case really was.

> **Everything here is synthetic.** Merchants, customers, accounts and payments are invented. No real
> money moves, and the QR codes use our own demo format. See [limitations](docs/limitations.md).

## QR codes

On **New Payment**, upload a QR image or take a picture with the camera. The merchant, account and
amount come from the code and cannot be edited on screen (**Demo controls** set the customer, device
and city). The code is checked at once: account against the registry and blacklist, signature, and whether the shop
is registered in your city. Sample codes are in [docs/qr_samples](docs/qr_samples/): genuine, fake
sticker, altered amount and another city, plus nine that land in the Review Queue. Recreate them with `python scripts/make_qr_samples.py` in `backend/`.

## How it decides

1. **Behaviour features** are computed from earlier payments only: amount against the customer's
   usual spend, recent payment count, new device, unfamiliar city, night time and similar.
2. **A random forest model** turns them into a score from 0 to 1.
3. **Business rules** check the blacklist, whether the receiving account is registered to the
   merchant, and bursts of payments from a new device.
4. The **stricter** of the model and the rules wins, with one exception: when a new device is the
   only strong warning sign, the payment goes to review instead of being blocked.
5. After a QR scan that shows **Danger**, that customer cannot have a payment to that account
   approved automatically for 10 minutes.

## Secure payment step

When a payment is approved (or an analyst marks a held one legitimate), the payer, receiving account
and amount are locked and signed with the server's `SECRET_KEY`. **Pay** then sends it to a
**simulated** processor. A changed or repeated request is rejected, and the amount the processor
reports is compared with the approved one (matched or mismatch). A blocked payment can never be
paid. QR payments and account transfers both use this step.

## Account transfer (second payment method)

On **New Payment**, choose **Account transfer**. **Check recipient** flags an unknown or blacklisted
account, or a name that does not match the holder. For a new recipient it also asks for the last
4 digits of their phone number, to tell apart people with the same name. The behaviour check has its own model and two
rules, for account takeover and mule accounts. Then the same review queue and secure payment step
apply. Test results: [docs/evaluation_transfer.md](docs/evaluation_transfer.md). Without the
transfer data and model (see Setup), QR still works.

## Customer reports

After paying, the customer can **Report this payment**. It returns to the analyst queue. If the
analyst confirms fraud, they can also block the receiving account, so later payments to it are
refused. A report alone blocks nothing.

## Documents

- [Demo script](docs/demo.md)
- [Test results](docs/evaluation.md) and [precision-recall points](docs/pr_curve.csv)
- [Data card](docs/data_card.md)
- [Stress test on new devices](docs/stress_test.md) and
  [stability across seeds](docs/seed_stability.md)
- Every payment has a printable case report (PDF through the browser, or JSON) with a fingerprint, for investigations.
- [Security](docs/security.md) (includes the optional Gemini analyst assistant)
- [Limitations](docs/limitations.md)

## Requirements

- Python 3.10+ (developed on 3.12)
- Node.js 20.19+ or 22.12+, with npm
- No GPU needed

## Setup (once)

From the project's root folder, on macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
python scripts/train_model.py     # trains the QR model; needed before the API can decide
python scripts/generate_transfers.py   # synthetic transfer data
python scripts/train_transfers.py      # trains the transfer model
cd ../frontend
npm ci
```

On Windows (PowerShell), replace the first two lines with `py -m venv .venv` and
`.venv\Scripts\Activate.ps1`.

Settings are optional: copy `backend/.env.example` to `backend/.env` to change them.

## Run

Terminal 1, from the root folder:

```bash
source .venv/bin/activate
cd backend
python run.py   # FLASK_DEBUG=1 python run.py reloads when you edit code
```

Terminal 2:

```bash
cd frontend
npm run dev
```

Open http://localhost:5173. The header shows **API online** when both are running. Port 5000 is the
API only, so http://127.0.0.1:5000 alone shows "Resource not found"; that is expected.

To start again with no payments, stop the backend and delete `backend/instance/sentinel.db`.

## API

| Method and path | Purpose |
|---|---|
| `GET /api/health` | Is the server up |
| `POST /api/payments` | Assess a payment |
| `GET /api/payments` | Payments checked so far |
| `POST /api/payments/<transaction_id>/report` | Customer reports a payment that was sent |
| `POST /api/transfer/check` | Check a transfer recipient before sending |
| `POST /api/payments/<transaction_id>/pay` | Send an approved payment once (simulated) and check the right amount arrived |
| `GET /api/reviews` | Cases waiting for an analyst, and blocked payments to check |
| `POST /api/reviews/<transaction_id>` | Record `CONFIRMED_FRAUD`, `LEGITIMATE` or `ESCALATED` |
| `GET /api/log` | Every system decision and analyst action |
| `GET /api/summary` | Counts; system flags and analyst-confirmed fraud are separate |
| `GET /api/options` | Choices for the payment form |
| `POST /api/qr/decode` | Read a QR image (form field `image`, up to 5 MB, not saved) |
| `GET /api/evaluation` | Saved test results |

```bash
curl http://127.0.0.1:5000/api/payments \
 -H 'Content-Type: application/json' \
 -d '{"payer_id":"P0001", "merchant_id":"M0001",
 "beneficiary_id":"SYN-ALG-0001-01", "amount_dzd":2500,
 "device_id":"D-0001", "city":"Constantine"}'
```

## Tests and checks

```bash
cd backend && python -m pytest -q                   # with the virtual environment active
cd frontend && npm run lint && npm run build
```

## Data

The CSV files in `backend/dataset/` are included: 60 merchants, 300 customers and 60,000 payments
from 15 October to 13 December 2026, 2.8% of them labelled fraud. `is_fraud` and `fraud_type` are
never model inputs.

To regenerate them (same seed, same content), run `python scripts/generate_data.py` in `backend/`,
then train again. `python scripts/seed_db.py` can load the registry into SQLite; the app does not
need it, and **it clears saved payments and decisions**.

## Project layout

```
backend/
  app/core/              shared: behaviour history, decision engine, input checks
  app/methods/qr/        QR only: reading codes, signing, registry rules
  app/methods/transfer/  transfers: recipient check, takeover and mule rules
  app/payment_security/  lock, simulated processor, reconciliation
  app/services/          live assessment, analyst decisions, log
  app/routes/            REST endpoints
  app/models/            database tables
  scripts/               data generation, training, database loading
  dataset/               synthetic data
  tests/
frontend/src/            React screens
docs/                    demo script, results, data card, limitations
```
