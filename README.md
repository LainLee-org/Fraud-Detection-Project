# Sentinel Finance

AI-assisted QR payment fraud detection for the C1 hackathon challenge. It checks a QR payment's
beneficiary against a trusted merchant registry, scores the transaction with a machine-learning
model, and returns a **simulated** APPROVE / REVIEW / BLOCK decision with an explanation.

> **Everything here is synthetic.** All merchants, accounts and transactions are fictional, the QR
> format is a prototype format (not an official Algerian or banking standard), and no real payment
> is ever processed.

## Status

| Phase | Scope | State |
|---|---|---|
| 1 | Project foundation, backend + frontend running and connected | Done |
| 2 | Synthetic dataset, merchant registry, database | Done |
| 3 | QR security engine | Registry check done; QR image decoding not started |
| 4 | ML fraud model and rules | Done ([results](docs/evaluation.md), [data card](docs/data_card.md)) |
| 5 | Combined risk assessment, decision log | Done |
| 6 | Frontend pages wired to the API | Done (payment form, review queue, dashboard, transactions) |
| 7 | Testing, demo scenarios, limitations | Not started |

Real-time alerts will use **polling** (simple and reliable); Flask-SocketIO is optional later.

## Requirements

- Python 3.10+ (developed on 3.12)
- Node.js 18+ and npm (developed on Node 22)
- No GPU needed

## Setup

### 1. Backend (Flask)

macOS / Linux:
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run.py
```

Windows (PowerShell):
```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python run.py
```

The API runs at http://127.0.0.1:5000. Check it: http://127.0.0.1:5000/api/health

### 2. Frontend (React + Vite) in a second terminal

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The header shows **API online** when the frontend can reach Flask
(the Vite dev server proxies `/api` to port 5000).

## API

Train the model once first: `cd backend && python scripts/train_model.py`.

| Method and path | Purpose |
|---|---|
| `POST /api/payments` | Assess a payment: approve, review or block, with reasons |
| `GET /api/reviews` | Cases waiting for an analyst |
| `POST /api/reviews/<transaction_id>` | Record `CONFIRMED_FRAUD`, `LEGITIMATE` or `ESCALATED` |
| `GET /api/log` | Every system decision and analyst action |
| `GET /api/summary` | Counts; system flags and analyst-confirmed fraud are separate |

```bash
curl -X POST http://127.0.0.1:5000/api/payments -H 'Content-Type: application/json' -d '{
  "payer_id": "P0001", "merchant_id": "M0001", "beneficiary_id": "SYN-ALG-0001-01",
  "amount_dzd": 300, "device_id": "NEW-DEVICE", "city": "Constantine"}'
```

The API has no login, so run it on your own machine only. Analyst names are not verified.

## Tests and checks

```bash
cd backend && source .venv/bin/activate && python -m pytest -q   # backend tests
cd frontend && npm run lint && npm run build                     # frontend checks
```

## Database and synthetic data (Phase 2)

All merchants, payers, beneficiaries and transactions are **synthetic demo
data** with invented identifiers (`M0042`, `P0117`, `SYN-ALG-0042-01`). No real
RIB/CCP numbers, people, or payments are involved.

From the `backend` folder (virtualenv activated, see Setup above):

```bash
python scripts/generate_data.py                    # write the CSVs (seeded, ~60,000 transactions)
python scripts/seed_db.py                          # create tables + load the merchant registry
python scripts/seed_db.py --with-transactions      # also load the 60,000 transactions
```

Windows (PowerShell) uses the same commands after activating `.venv`.

This creates `backend/instance/sentinel.db` (SQLite) and writes the generated
files to `backend/dataset/`: `merchants.csv`, `beneficiaries.csv`, `payers.csv`,
`devices.csv`, `blacklisted_destinations.csv`, `transactions.csv`. The CSVs are
git-ignored generated artefacts — regenerate them any time with the command
above (same seed ⇒ identical files). Re-running `seed_db.py` clears and reloads
the demo tables, so it is safe to run repeatedly.

Dataset summary: 60 merchants, 300 payers, ~390 devices over 10 Algerian cities;
60,000 transactions over 60 days (2026-10-15 to 2026-12-13) with ~2.8% fraud
across six simulated scenarios (QR beneficiary swap, unusual amount, bursts,
mule fan-in, account takeover, device/location anomalies). In `transactions.csv`,
`is_fraud` is the ground-truth label and `fraud_type` is analysis-only — neither
is ever used as a model feature.

## Project layout

```
backend/
  run.py, config.py        entry point and settings (thresholds are configurable via .env)
  app/routes/              REST endpoints
  app/models/              database models
  app/services/            business logic (risk assessment, alerts)
  app/qr_security/         QR decoding and verification
  app/fraud_detection/     features, model loading, explanations
  dataset/                 generated synthetic data (CSVs, git-ignored)
  trained_models/          saved model files
  scripts/                 generate_data.py (registry + dataset), seed_db.py (load into SQLite)
  tests/
frontend/src/
  pages/ components/ layouts/ services/ hooks/
docs/                      QR format spec, evaluation notes (added as built)
```

## Security notes

- Fictional data only; no bank credentials or personal data are stored.
- Uploads are restricted to small image files; content decoded from a QR code is treated as text and
  never opened or executed.
- Payment approval is simulated and labelled as such in the UI.
