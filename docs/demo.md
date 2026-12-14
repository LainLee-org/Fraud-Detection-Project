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

Click **Burst from a new device**. Expected: four payments, **BLOCK**.

> "Four small payments in seconds from a device we have never seen for this customer. Each amount
> looks harmless. The model uses the new device, and from the third payment a rule also sees the
> burst. Every decision comes with reasons."

## 4. The swapped QR (30 seconds)

Choose customer **Nadia Hammoudi (P0002)**. Then either click **Upload QR image** and pick
`docs/qr_samples/fake_sticker.png`, or show that picture on a phone and use **Use camera** →
**Take picture**. The receiving account changes to `SYN-ALG-8000-01`. Click **Check payment**.
Expected: **REVIEW**.

If the camera or upload fails, click **Unregistered account** instead.

> "Someone has put their own account behind a shop's QR code. The model alone can miss this, because
> the behaviour looks normal. The registry rule catches it. That is why we use both."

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
| What about a customer with a new phone? | They may be blocked, especially for a small amount. It is our biggest known weakness. An analyst can clear them, but the payment has to be made again. |
| Do you scan real QR codes? | We read QR images from a file or the camera, in our own demo format. It is not an official banking format, and we do not check signatures. |
