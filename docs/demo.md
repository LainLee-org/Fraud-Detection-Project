# Demo script (about 3 minutes)

## Before you start

1. Stop the backend and delete `backend/instance/sentinel.db`, so the counts start at zero.
2. Start the backend and the frontend (see the [README](../README.md)).
3. Open http://localhost:5173 and check the header says **API online**.

Click each example **once**, in this order. Earlier payments count, so repeating an example changes
its result.

## 1. The problem (20 seconds, Dashboard)

> "QR payments are instant and hard to reverse. We check each one before it goes through and answer
> approve, review or block. All our data is synthetic."

## 2. An honest payment (20 seconds, New Payment)

Click **Normal payment**. Expected: **APPROVE**.

> "A usual amount, on the customer's own phone, to the shop's registered account. Nothing gets in
> the way."

## 3. The hard case (40 seconds)

Click **Burst from a new device**. Expected after the normal payment: **REVIEW**, then **BLOCK**
three times.

> "Four small payments in seconds from a device we have never seen for this customer. The first
> could be an honest new phone, so a person checks it. Once more payments follow within minutes,
> we block. Every decision comes with reasons."

## 4. The swapped QR (30 seconds)

Choose customer **Nadia Hammoudi (P0002)** and set **City** to **Constantine**. Then either click
**Upload QR image** and pick `docs/qr_samples/fake_sticker.png`, or show that picture on a phone and
use **Use camera** → **Take picture**. A red **Danger: do not pay** box appears before any payment.
Then click **Check payment** to show that the system also sends it to **REVIEW**.

If there is time, scan `genuine_shop.png` (checks passed), `altered_amount.png` (signature does not
match) and `other_city.png` (location warning).

If the camera or upload fails, click **Unregistered account** instead.

> "Someone has put their own account behind a shop's QR code. The model alone can miss this, because
> the behaviour looks normal. The scan warns the customer at once: the account is not the shop's and
> the code is not signed. That is why we use both."

## 5. The analyst (30 seconds, Review Queue)

Open the case, add a note such as "account not in registry", and click **Confirmed fraud**.

> "A flag is only a candidate. A person decides, and the decision is logged."

Scroll to **Blocked by the system**:

> "Blocked payments are listed too. If an honest customer with a new phone is stopped, an analyst
> can clear them."

Then open **Transactions** and show the decision log.

## 6. Results and limits (40 seconds, Dashboard)

> "System flags and analyst-confirmed fraud are counted separately. We trained on earlier payments
> and tested on 9,000 later ones: we flagged 227 of 241 frauds, and 154 of 8,759 honest payments.
> We wrote the fraud patterns ourselves, so real results would be much weaker."

Point at the curve: "This is the trade-off. Catching more fraud costs more false alarms. The two
dots are our review and block thresholds."

## Likely questions

| Question | Answer |
|---|---|
| Why synthetic data? | No public labelled Algerian QR dataset was identified. |
| Which model, and why? | A random forest. It beat logistic regression on the validation period (average precision 0.647 against 0.569). |
| Why these two thresholds? | They are our assumptions: the model flags at most 2% of honest payments, and blocks at 90% precision or better, both measured on validation. A bank would set them from its own costs. |
| Missed fraud or false alarms? | On validation, the model alone caught 56% of fraud when flagging 0.5% of honest payments, and 74% when flagging 10%. |
| What about a customer with a new phone? | If that is the only warning sign, we send the payment to review instead of blocking. In our stress test this took blocks on one small purchase from 223 of 300 to none. Three quick purchases on a new phone are still usually blocked. |
| What did that rule cost? | On the test period, 6 frauds are now held for review instead of blocked. |
| Is 94% a lucky result? | Across five datasets, fraud flagged ranged from 92% to 94%. That shows stability, not real-world accuracy. |
| Can you detect every swapped sticker? | No. A genuine code from another nearby shop would pass, so we show the shop name and ask the customer to confirm it. |
| Do you scan real QR codes? | We read QR images from a file or the camera, in our own signed demo format. It is not an official banking format. |
