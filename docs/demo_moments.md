# B4L Smart Badminton Center: demo moments

The demo data is synthetic and seeded so that five realistic situations appear every time the pipeline runs. Each one is stored in the table `b4l_bronze.demo_moments`, anchored to the snapshot date, and checked by the data-quality gate in the generator notebook (31 of 31 checks passed on the reference run).

- **Snapshot date (as_of_date):** Monday 23 November 2026, so 24 to 30 November count as "upcoming" in the apps.
- **Seed:** 20261123
- **Staff app:** the `b4l-staff-ops` app (URL in the Databricks Apps page of the workspace)
- **Sponsor Portal:** the `b4l-sponsor-portal` app (URL in the Databricks Apps page of the workspace)
- **Players are pseudonymised.** The app shows the first 8 characters of a keyed hash (HMAC-SHA256) followed by "…". The raw player IDs below (P0xxxx) exist only in the bronze layer; the apps work with pseudonyms.

| # | Moment | When | Where in the staff app |
|---|---|---|---|
| 1 | Rainy Saturday spike | Sat 28 Nov, 10:00 | Court heatmap, then Pricing impact |
| 2 | Quiet Tuesday lunch | Tue 24 Nov, 12:00 | Slots & prices, then Pricing impact |
| 3 | Drifting evening regular | Snapshot 23 Nov | Players > At-risk & expiring passes, then Concierge messages |
| 4 | Likely late cancellation, waitlist backfill | Thu 26 Nov, 19:00, Court_05 | Slots & prices, then Concierge messages |
| 5 | Pass Chrono about to expire | Expires Mon 30 Nov | Players > At-risk & expiring passes, then Concierge messages |

## 1. Rainy Saturday spike

**The situation.** Heavy rain is forecast for Saturday. Weekend demand goes up, courts fill early and the waitlist grows.

**Where to show it**

- Open **🗓️ Court heatmap** and set the day to **Sat 28 Nov**. The Day outlook strip shows the heavy rain forecast.
- At 10:00, **6 of 16 courts** are already booked, five days ahead.
- Open **📈 Pricing impact**, section "One slot: why this price?", and pick the **rainy Saturday 10:00** slot.

**What the AI recommends.** It keeps the **CHF 25 weekend tariff** (rule: keep tariff). Weekend prices only move when the expected gain is at least 15%, and passes are never re-priced.

**Talking point.** "The model sees the weather and the demand, but the guardrails decide. Busy Saturdays don't automatically mean higher prices for members."

**Databricks features.** Weather data joined in Lakeflow silver tables, the demand model scored in batch, and the guardrails applied in the gold pricing table.

## 2. Quiet Tuesday lunch

**The situation.** Tuesday lunch is booked well below its usual level. A lower lunch price (Tarif midi) can fill empty courts without touching the evening.

**Where to show it**

- Open **💶 Slots & prices** and set the upcoming day to **Tue 24 Nov**.
- In "Demand for the day", 12:00 is shown in red: **1 of 15 courts booked**, against a usual fill of **64%** over the last four weeks.
- Under "Price decisions · one court at a time", pick start time **12:00**. The AI price is **CHF 28 instead of CHF 32**.
- Approve it, or override it with a reason. The decision appears in the **Action log** with the staff member's name.
- In **📈 Pricing impact**, pick the **Tuesday 12:00** slot to show the demand curve behind CHF 28.

**Note.** Approving really writes to Lakebase. Don't click it if you want to keep the state clean for the next demo.

**Talking point.** "The AI proposes, staff decide. Every decision is logged with who made it and why."

**Databricks features.** Demand model scored in batch into gold tables, Databricks App (Streamlit), and Lakebase Postgres for the staff decisions and action log.

## 3. Drifting evening regular

**The situation.** A long-standing evening regular has stopped coming. Retention offer: a CHF 10 stringing voucher or a doubles invite with their usual partners.

**The player.** **`a0d88471…`** is an Evening Regular, Intermediate level and French-speaking, who usually plays at 14:00 (raw ID P02866). They have **0 plays in the last 30 days** against a usual 2 a month, and last played 75 days ago. Their churn probability is **77%**, rated high (15th highest of all players).

**Where to show it**

- Open **👥 Players > ⚠️ At-risk & expiring passes**. The **At-risk regulars** list is sorted by usual visits per month, so this player is further down the list.
- Open **✉️ Concierge messages**, choose the **retention voucher** trigger and pick `a0d88471…`.
- The app drafts a message in French offering the stringing voucher. Edit it, then approve. It is logged, not sent.

**Talking point.** "Staff never see a name or a phone number, only a pseudonym and the behaviour that matters. The message is drafted in the player's language."

**Databricks features.** Churn model registered in Unity Catalog with MLflow and scored in batch, pseudonymised player IDs, message drafts from templates in the player's language, and Lakebase for the approval log.

## 4. Likely late cancellation, waitlist backfill

**The situation.** A Thursday 19:00 booking was made by a player with a history of late cancellations. Players are waiting for that evening. If the booking is cancelled, the court is offered to the next player on the waitlist.

**The booking.** Booking **B019160**, **Court_05**, Thursday 26 November at 19:00, made by **`60c96e51…`** (raw ID P00791, Evening Regular, Advanced, French-speaking).

- Late-cancellation probability **29%**, rated **high**.
- 8 of the booker's 11 previous bookings were cancelled late.
- **5 open waitlist requests** match the slot.
- Suggested action: "Confirm with the booker 24 h before; line up the next waitlisted player".

**Where to show it**

- Open **💶 Slots & prices** and set the day to **Thu 26 Nov**. At 19:00, 9 of 16 courts are booked so far. Scroll to "Bookings at risk of late cancellation": 69 bookings scored, 7 of them high risk. B019160 is second in the table (29%, 8 of 11 past bookings late, 5 on the waitlist), after B019202 on Court_01 at 20:30 (37%).
- Open **👥 Players > ✉️ Concierge messages** and choose the **waitlist backfill** trigger to draft the offer for the next player on the waitlist.

**Talking point.** "We don't penalise the player. We confirm early and line up a replacement, so the court isn't left empty."

**Databricks features.** Cancellation-risk model scored in batch, gold tables joined with the silver waitlist, the risk panel in Slots & prices, and the concierge workflow in the app.

## 5. Pass Chrono about to expire

**The situation.** A Pass Chrono holder has unused hours and the pass expires within days. The reminder asks them to book before the expiry date.

**The player.** **`5375c884…`** is an Evening Regular, Intermediate level and English-speaking (raw ID P02496). They have **21 hours left** on a pass that expires on **Mon 30 Nov 2026** (7 days after the snapshot).

**Where to show it**

- Open **👥 Players > ⚠️ At-risk & expiring passes**. The list **Pass Chrono expiring ≤ 14 days** (19 passes) is sorted by days to expiry, then by hours left.
- Open **✉️ Concierge messages**, choose the **Pass Chrono expiry** trigger and pick `5375c884…`. The reminder is drafted in English.

**Talking point.** "Unused prepaid hours are a bad experience for the player and a future refund dispute for the club. A reminder at the right time fixes both."

**Databricks features.** Pass wallet features in gold, language-aware message drafts, and the staff approval step in Lakebase.

## Before the demo

- Run `b4l_demo_job` on the morning of the demo. An empty as_of_date means today, and the moments move to the new date.
- The figures in this document come from the run with snapshot 23 Nov 2026. A rerun with another date regenerates the data, so the dates, players and counts will change.
- Approving prices, sending concierge drafts and creating lobbies all write to Lakebase. Decide beforehand whether you want to click them live.
- The run evidence (job tasks, pipeline row counts and data-quality results) is committed in the repo under `evidence/run_25222578340324/`.
