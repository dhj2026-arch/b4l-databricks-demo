# Objection handling: business and technical stakeholders

Likely objections from the customer conversation, with answers grounded in what the demo actually does. Items marked **Gap** are things the demo does not handle today; raise them before the customer does.

How to answer each one: acknowledge what is fair about the concern, answer with something concrete from the demo, then say what the pilot will measure.

## Business stakeholder (Dominique / Direction, possibly the foundation board)

**1. "Dynamic pricing doesn't fit a foundation. We're here to make badminton accessible."**
- Most price moves are discounts on quiet off-peak slots, so courts get cheaper, not dearer.
- Passes, family, school and club rates never change. Prices stay between CHF 18 and CHF 42 and only move when the expected gain is at least 10% (15% at weekends).
- Staff approve every price. Present it as a "Tarif midi" rather than as dynamic pricing.

**2. "Someone who booked early pays CHF 32 and then sees the same slot at CHF 28."** (Gap)
- The demo doesn't handle this today.
- Proposed pilot rule: publish off-peak prices in advance (for example 14 days ahead) and never drop below a price someone has already paid, or credit the difference.
- This is the "book early" pricing plan already drafted.

**3. "+1% from pricing is tiny. Why bother?"**
- The pricing rules are deliberately cautious: the only rule set that gained at every assumed price sensitivity.
- Pricing is one of four levers. Retention (CHF 12k), backfilling late cancellations (CHF 10k) and sponsorship (CHF 16k) bring more.

**4. "The CHF 50,000 is made up. It's synthetic data."**
- Agree: it's an estimate, and the method is transparent. The data is calibrated to B4L's public figures (evenings 90% full, mornings 38%, about CHF 1.1M of court revenue a year).
- Each lever has its own measure in the pilot. After 12 weeks, B4L's own figure replaces the estimate.

**5. "Reception is already busy. Nobody has time for another screen."**
- One screen, one click to approve, suggestions arrive ready to send, Genie answers in French.
- The pilot starts read-only in weeks 3-4, so staff can judge whether it saves time before it asks anything of them.

**6. "We already have Deciplus."**
- Deciplus stays the booking system; players book exactly as today.
- This adds what Deciplus doesn't do: predictions, suggested actions, an audit log, sponsor reporting and questions in plain language.

**7. "What does it cost?"**
- One daily job of about 10 minutes on serverless compute, two small apps and a small Lakebase database.
- Estimated at about USD 500-900 a month at list prices, mostly the apps and the SQL warehouse being available (see `docs/cost_estimate.md`). Give it as a range, to be measured in the pilot. Budget limits can cap the spend.

**8. "Players won't like being targeted by AI messages."**
- Staff edit and approve every message; nothing is sent automatically.
- Only players who agreed to be contacted through Deciplus, in their own language, with a useful offer (a stringing voucher or a doubles invite).

**9. "Will sponsors actually want this? And can they see our players?"**
- Sponsors never see individuals: only totals for groups of at least 10, and only for their own contract.
- Proof of delivery helps renewals. Example: Volant Sports is behind on delivery and renews on 31 December.

**10. "Who owns this after the pilot?"**
- Dominique is accountable for the total. Lever owners: reception lead, community and coaching lead, partnerships lead.
- Ask B4L to confirm these roles (slide "What we need from B4L").

## Technical stakeholder (IT, the Deciplus admin, or an external provider)

**1. "How do you get the data out of Deciplus?"**
- A scheduled export or the API drops files into a Unity Catalog volume; Auto Loader picks them up.
- The pipeline already handles schema changes (rescued-data column), quality checks and quarantine of bad rows.
- Open question: does Deciplus record searches and views, or only completed bookings?

**2. "How do approved prices get back into Deciplus?"** (Gap)
- Approved prices are stored in Lakebase only; nothing writes back to Deciplus.
- Pilot: staff enter the few off-peak prices in Deciplus by hand. API integration later, if Deciplus supports it.

**3. "Data protection under Swiss law (nFADP), and where is the data stored?"**
- Players become keyed pseudonyms (HMAC) in silver, with the key in a secret scope. Raw personal data stays in bronze with restricted access.
- Groups of at least 10 for audience figures, a row filter per sponsor, a separate identity per app with minimal access.
- Location: a workspace in a Swiss region is possible depending on the cloud; confirm before promising.

**4. "The models are trained on simulated data. Why trust them?"**
- Agree: the fill model learned from simulated price tests, so the backtest only checks the logic against the simulator's own assumptions.
- The pilot fixes this: a real price test, then retrain and rerun the backtest. The model is constrained so a higher price never predicts more bookings, and MLflow tracks its scores on held-out data. See `docs/model_choice.md` and `docs/pricing_simulation_qa.md`.

**5. "Will it work on our messy real data?"**
- The pipeline enforces a data contract with quality rules; bad rows are quarantined, not silently dropped.
- Weeks 1-2 of the pilot check the figures against B4L's own reports before anyone uses them.

**6. "Why batch scoring and not real-time?"**
- Courts are booked days ahead, so a daily score is enough and cheaper. A serving endpoint can be added if real-time pricing ever pays off.

**7. "Lakebase is one more database to run."**
- It's managed Postgres. The apps need fast transactional writes and an audit log, and Unity Catalog stays read-only for the apps.

**8. "Vendor lock-in?"**
- Open formats (Delta tables, Postgres), Python and Streamlit code, everything in git as one Asset Bundle.

**9. "We don't have a data team. Who maintains it?"**
- One bundle, one daily job, 250 automated tests, job alerts, and run evidence committed with the code.
- Offer support during the pilot and a handover plan as one of its outputs.

**10. "It was built by an AI agent. Is the code any good?"**
- Written spec-first and reviewed at every step by a person, with 250 tests. The repo and run evidence can be inspected.

**11. "Can Genie give wrong answers?"**
- Genie only uses the curated gold tables, so answers match the apps, and it always shows the SQL it generated.

**12. "Who can open the apps?"**
- Databricks Apps sign in with the workspace login (SSO). The sponsor portal shows each sponsor only its own data, enforced in Unity Catalog, not in the app.

## The five to rehearse most

1. Early bookers paying more than a later discount: emotional for a foundation, and a real gap.
2. "The CHF 50k is synthetic": concede it quickly, then turn to the pilot measures.
3. No write-back to Deciplus: raise it before they do.
4. Staff time: the reception lead's support matters more than any feature.
5. Data protection and location: have the pseudonym and row-filter story ready; don't over-promise on the Swiss region.
