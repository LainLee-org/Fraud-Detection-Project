# Demo script (about 5 minutes)

## Before you start

1. Stop the backend and delete `backend/instance/sentinel.db`, so the counts start at zero.
2. Start the backend and the frontend (see the [README](../README.md)).
3. Open http://localhost:5173 and check the header says **API online**.

Click each example **once**, in this order. Earlier payments count, so repeating an example changes
its result.

If time is short, skip step 7: C1 is about QR.

## 1. The problem (20 seconds, Dashboard)

> "QR payments are instant and hard to reverse. We check each one before it goes through and answer
> approve, review or block. All our data is synthetic."

## 2. An honest payment (20 seconds, New Payment)

Click **Normal payment**. Expected: **APPROVE**.

> "A usual amount, on the customer's own phone, to the shop's registered account. Nothing gets in
> the way."

## The protected payment (20 seconds, right after the honest payment)

On the same result, click **Changed amount**: the payment is rejected. Then click
**Pay 2,500 DZD**: the result shows **Matched**.

> "Approval is not the end. The amount and account are locked, an approval works only once, and we
> check that what left the customer is what reached the shop. The processor here is simulated."

## 3. The hard case (40 seconds)

Click **Burst from a new device**. Expected after the normal payment: **REVIEW**, then **BLOCK**
three times.

> "Four small payments in seconds from a device we have never seen for this customer. The first
> could be an honest new phone, so a person checks it. Once more payments follow within minutes,
> we block. Every decision comes with reasons."

## The dishonest processor (20 seconds, after the burst)

Open **Demo controls** and choose **Sofiane Amrani (P0008)**. Upload
`docs/qr_samples/genuine_shop.png`, click **Check payment** (expected: **APPROVE**), then
**Shop underpaid**: the result shows **Mismatch**. Do not click **Normal payment** a second time
instead: it adds to the first customer's history and changes what the burst shows.

## 4. The swapped QR (30 seconds)

Open **Demo controls**, choose **Nadia Hammoudi (P0002)** and set **City** to **Constantine**. Then
either click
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

Open the case and click **Summarise this case**, then **What should I check?**.

> "The assistant only rewrites the system's own facts. It never says fraud or not fraud."

Then add a note such as "account not in registry", and click **Confirmed fraud**.

> "A flag is only a candidate. A person decides, and the decision is logged."

Scroll to **Blocked by the system**:

> "Blocked payments are listed too. If an honest customer with a new phone is stopped, an analyst
> can clear them."

Then open **Transactions** and show the decision log.

Back on the **Dashboard**, the **Analyst KPIs** card now shows the share of flags the analysts cleared
or confirmed, how long cases wait, and which signal caused the most wrong flags.

> "Only analyst decisions count here. A flag alone is never counted as fraud."

## 6. Results and limits (40 seconds, Dashboard)

> "System flags and analyst-confirmed fraud are counted separately. We trained on earlier payments
> and tested on 9,000 later ones: we flagged 227 of 241 frauds, and 154 of 8,759 honest payments.
> We wrote the fraud patterns ourselves, so real results would be much weaker."

Point at the curve: "This is the trade-off. Catching more fraud costs more false alarms. The two
dots are our review and block thresholds."

## 7. A second payment method (45 seconds, New Payment, Account transfer)

Click **Usual transfer** (expected: **APPROVE**), **Account takeover** (**BLOCK**), then
**Mule account** (two **REVIEW**, then three **BLOCK**). On Dashboard, switch the test results to
**Account transfer**.

> "The same queue and payment protection serve a second method, with its own fraud patterns, data
> and model. QR is our challenge focus; transfers show the design can grow. Its results are on data
> we invented, and it has been tested less than QR."

**Wrong recipient name** and **Same name, wrong account** (both **REVIEW**) are optional extras.
The second shows two accounts under the name Walid Ould Ahmed, told apart by the phone ending.
To type it yourself: account `SYN-ALG-C9039-01`, name `Walid Ould Ahmed`, digits `2689` (held);
with `6342` the recipient check passes. Click each example once.

## The case report (20 seconds, any payment)

Open **Transactions**, click a payment, then **Case report** (also a link under each case in the Review
Queue). Click **Print or save as PDF**, or **Download JSON**.

> "Every payment has a full record for an investigation: the payment, the system's reasons, the QR
> check, the analyst's verdict and note, and a timeline. A fingerprint shows if the file was changed
> afterwards."

## More codes that land in the Review Queue

Upload any of these in **New Payment** (in `docs/qr_samples/`) and click **Check payment**:

| File | What to do | Result |
|---|---|---|
| `review_unsigned_copy.png` | nothing else | Held: the scan check fails (no signature) |
| `review_wrong_signature.png` | nothing else | Held: the scan check fails (wrong signature) |
| `review_unsigned_shop15.png`, `review_unsigned_7000.png` | nothing else | Held: unsigned code at other shops |
| `review_unsigned_no_amount.png` | type an amount such as 3000 | Held: unsigned code with no amount |
| `review_wrong_signature_shop40.png` | nothing else | Held: wrong signature at another shop |
| `review_new_phone_9000.png` | **Demo controls**, any customer, **Use a new device** | Held: 9,000 DZD from a new phone |
| `review_new_phone_12000.png` | same | Held: 12,000 DZD from a new phone |
| `review_new_phone_shop2_9000.png` | same | Held: another shop, from a new phone |

The unsigned and wrong-signature codes are always held. The others were held for the four customers we tried (P0001, P0003,
P0005, P0007) with the trained model, but a score can change if the model is retrained, so check
them before a demo. Recreate the images with `python scripts/make_qr_samples.py` in `backend/`.

## The honest customer who was held (optional, two windows)

Use one window for the customer (New Payment) and one for the analyst (Review Queue). Do this on a
fresh database. In **Demo controls**, choose **Sofiane Amrani (P0008)** and click **Use a new
device**. Upload `docs/qr_samples/other_city.png` and click **Check payment**: **Held for review**.
In the analyst window click **Legitimate**. Within a few seconds the customer window shows
**Cleared by the bank** with a **Pay** button. Keep the customer window open: leaving the page loses
the result, and the payment is then paid from Transactions.

## Report, confirm, block, protect (optional, two windows)

On a fresh database, choose **Account transfer** and click **Usual transfer**, then **Pay**. Click
**Report this payment** and send it. In the analyst window, tick **also block account** and click
**Confirmed fraud**. Back in the customer window, click **Usual transfer** again: it is now
**Blocked**.

> "Some scams look normal when they happen. One customer's report, checked by a person, protects
> the next one. It does not recover the first customer's money."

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
