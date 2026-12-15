# Security

What protects this prototype, how it was checked, and what is still missing. Everything runs on
synthetic data and simulated money.

## What protects it now

| Protection | What it stops | Where |
|---|---|---|
| Signed payment lock (HMAC) | A payment changed between the decision and the payment: a different amount or recipient is refused | `app/payment_security/` |
| Destination checks | Fake or tampered QR codes, unregistered or blocked accounts, wrong recipient name or phone ending | `app/methods/` |
| Input checks on the server | Missing or oversized fields, amounts over 5,000,000 DZD, malformed phone endings, wrong image types | `app/core/inputs.py` |
| Request limits | A flood of requests. Per client address: 300 a minute, and 60 a minute for POSTs | `app/security.py` |
| Phone-ending lockout | Guessing a recipient's 4 digits. After 5 wrong endings for one account, that account is locked for 10 minutes for that client, even for the right digits | `app/security.py` |
| Response headers | Content sniffing, framing, caching of API answers, scripts loading from the API | `app/security.py` |
| CORS limited to our own site | Other websites calling the API from a visitor's browser | `config.py` |
| Debug mode off by default | The Flask debugger, which lets anyone who reaches it run code. It is refused on any non-local address | `run.py` |
| No secrets in the repository | Leaked keys. The only key is read from `SECRET_KEY`, and the demo default prints a warning | `.env.example` |
| Uploads read in memory | Stored or executed files. QR images are small, type-checked and never saved | `/api/qr/decode` |
| Decision log | Silent changes. Every decision and analyst action is recorded | `/api/log` |

The limits can be changed in `.env` (`RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_WRITES_PER_MINUTE`,
`MAX_WRONG_PHONE_ENDINGS`, `PHONE_LOCKOUT_SECONDS`). Tests are in `backend/tests/test_security.py`.

## The analyst assistant (AI)

The Review Queue has an optional assistant that summarises a flagged case and suggests checks. It
uses Google Gemini when `GEMINI_API_KEY` is set, and plain templates otherwise.

- The key lives in `backend/.env` only. That file is git-ignored. Never put a key in code, docs or
  commits.
- Only the fields of the case are sent (amount, city, decision, reasons, ids, the customer's own
  text, cut to a short length). No real customer data exists in this project; the data is synthetic.
  Free-tier content may be used by Google to improve its products, so check Google's terms before
  sending anything real, and do not send real customer data to an outside AI.
- It is advice only. It cannot approve, block or change a case, and every use is written to the
  decision log as "case assistant".
- Text from customers is treated as data, not instructions. Answers are cut to a short length, and
  each case allows 5 AI answers per 10 minutes. Any failure falls back to the template.

## What is not protected yet

- **No login.** Anyone who can open the site can use the analyst screens. A real system needs
  separate customer and analyst accounts, and the customer would already be signed in to their
  bank app.
- **Limits live in memory.** They reset when the server restarts and are not shared between
  servers. A real deployment keeps them in a shared store and at the gateway.
- **Client address.** Behind the development proxy every visitor looks the same, so the limits
  are shared. A real deployment must read the address from a proxy it trusts.
- **No HTTPS by default.** Use a tunnel or a real certificate for anything beyond a local demo.
  Phone cameras require HTTPS.
- **SQLite.** One file, no user accounts. A real system uses a database server with access control.
- **The audit log is not tamper-proof.** The same server writes and can change it.
- **The signing key is also the demo default** unless `SECRET_KEY` is set.
- **The development servers** (Flask and Vite) are not for production use.

## Dependency scan

Run on 15 December 2026: `pip-audit` on the 29 installed Python packages and `npm audit` on the
frontend packages. Both found **no known vulnerabilities**. This only covers vulnerabilities that
were published by that date, and it is not a review of our own code. Run both again before any
real use:

```bash
pip-audit            # after: pip install pip-audit
cd frontend && npm audit
```

## Secret scan

Run on 15 December 2026 over all 34 commits on every branch, and over the tracked files. It
looked for key and token formats (GitHub, AWS, Google, Slack, OpenAI and Anthropic keys, JWTs,
private keys), for `.env`, key, certificate and database files, and for passwords or keys
assigned to a value. It found **nothing**. The only key-like value is the placeholder in
`backend/.env.example` and the demo default in `config.py`, both written as such. This was a
pattern search, not a dedicated scanner, so it can miss unusual formats.

## How to run it safely

- Keep `HOST=127.0.0.1` unless you are showing the app on a phone.
- Set your own `SECRET_KEY` in `.env` (it is git-ignored).
- Do not use real customer or personal data, and never type a PIN, password or full card number
  into this app. It never asks for them.
- Stop any public tunnel when you have finished testing.
