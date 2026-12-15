# Limitations

This is a 48-hour prototype. It must not be used on real payments.

## Data and results

- **All data is synthetic** and not statistically representative of Algeria.
- We invented the fraud patterns and the model learned those patterns, so the test results are far
  better than should be expected on real payments.
- Test fraud is of the same kinds as training fraud. Nothing shows how new kinds would be handled.
- The registry rule matches how swapped-account and mule fraud were generated, so its near-perfect
  catch rate on them is a property of the data.
- The new-device burst, our hard case, appears only **3 times** in the test period.

## Decisions

- **Honest customers on a new phone are still held up.** One purchase usually goes to review; three
  quick purchases are usually blocked ([stress test](stress_test.md)).
- The rule that sends a lone new device to review was added after test results had been seen. On the
  test period it moved 6 frauds, and no honest payments, from block to review.
- About 4 in 10 flags in testing were honest payments.
- The 2% and 90% targets behind the thresholds are assumptions, not derived from real costs.
- The score ranks risk; it is not a calibrated probability of fraud.
- The reasons shown are facts about the payment and any rule that fired. They do not explain exactly
  how the model reached its score.
- Payments that were blocked or later confirmed as fraud still count in a customer's history.
- Analyst decisions do not retrain the model.

## Account transfer

- Less developed than QR: one model type was tried, and no stress test or repeat with other seeds.
- We invented account takeover and mule fraud ourselves, so the high test results mostly show the
  model can find our own patterns.
- On the test period the two rules caught nothing the model missed, and raised honest transfers
  flagged from 82 to 130. They are kept for their clearer reasons.
- The first transfers to a mule account can look normal and pass or only be held.
- Honest group collections can be flagged as a mule account.
- The name check compares against invented accounts. A real one needs the receiving bank.
- The phone ending separates people with the same name, so it catches mistakes, not scams: a
  scammer can give their own digits. The screen asks for it only for new recipients, the server
  does not require it. After 5 wrong endings for one account, that account is locked for 10
  minutes for that client, but the count is kept in memory and per client address.
- QR and transfer histories are separate, so a device known from QR payments is not yet known
  for transfers.

## Customer reports

- Reporting does not recover money, and only helps after someone has been harmed.
- A scammer can move to another account. Reports do not retrain the model.
- There is no login, so anyone can report or block in another person's name.
- A wrongly blocked account can only be unblocked by resetting the demo database.

## Case report

- It is a demo record built from synthetic data, not evidence for a court. The log is kept by the
  same server that makes the report, so it can be changed. The fingerprint only shows that a copy
  differs from the file that was made, not who made it.
- It contains names and account details and there is no login, so anyone who can open the site can
  open a report. A real system would limit it to analysts and log who opened it.
- The report is always in English so it reads the same in any language.

## Analyst assistant

- Drafts can be wrong or miss something. The analyst must check the facts before deciding.
- It was tested with a simulated service only. The live Gemini call depends on a valid key, the
  network and the free-tier quota.
- Real customer data must not be sent to an outside AI service. Only synthetic data is used here.

## Application

- The QR screen only pays what was scanned, but the server does not require a scan: a request sent
  straight to the API skips the signature check.
- QR codes use our own demo format, not an official Algerian or banking standard.
- The signing keys are in the repository, so anyone could sign a fake code. A real system would keep
  them on the bank's server.
- A genuine code from another shop in the same city passes every check. Only the customer reading the
  shop name can notice.
- After a Danger scan, that customer's payments to that account need at least review for 10 minutes.
  The memory is lost if the server restarts, and a payment typed in without scanning skips the
  signature check.
- The location warning uses the chosen city, not GPS, and honest travellers will see it.
- Taking a picture needs a camera and browser permission, and works on `localhost` or HTTPS only.
  A blurred or distant picture may not be read.
- No login. Analyst names are typed in and not verified.
- An analyst can clear a blocked payment, but that does not send it or reverse the block, and the
  customer has no screen to ask for a check.
- The payment processor is simulated, so the matched or mismatch result only shows the logic. A real
  system would compare records from the bank and the shop's settlement.
- Approval locks do not time out, and are signed with `SECRET_KEY`, whose default is a public
  development value. Set your own before showing this anywhere but your own computer.
- The "changed amount" and "shop underpaid" buttons are demo tools and would not exist in a product.
- One server process with a SQLite database; not tested under load or for security.
- The interface is in English only.
