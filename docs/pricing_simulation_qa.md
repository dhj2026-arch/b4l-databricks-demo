# Pricing simulation: questions and answers

Questions raised while reviewing the dynamic-pricing logic of the demo, with answers and a plan for a real pilot.

## 1. In the 4 replays, is the price for each slot picked at random?

Yes, but only in the 4 training replays (notebook `03_train_mlflow_models.py`, widget `n_replays`, default 4).

- The real history was sold at the published tariff, so price never varies and a model can't learn its effect.
- Each replay re-runs the same 24 weeks with the same players, weather, calendar and booking requests. Only the prices change.
- Every day and clock hour gets a random price from its tier's allowed range (`ml_features.exploration_price_grid`): CHF 1 steps, within ±40% of the tariff and between CHF 18 and CHF 42.
- The fill model is trained on these replays.

The backtest (notebook `03c`) does **not** use random prices. Each slot gets the price the fill model would have recommended two weeks ahead (`scoring.recommend_prices`):

- it picks the price with the highest expected revenue;
- it applies the default rules (`protect_evening_weekend`): at least a 10% gain (15% at weekends) and no discounts in the 2 hours before the evening tariff;
- passes, family rates, courses and club blocks keep their tariff.

## 2. How is the players' reaction to a price simulated?

Booking requests are drawn once from the seed (`demand.build_intents`): player, segment, wanted start, duration, how far ahead they book, willingness to pay, and whether they're flexible on time. They never depend on price.

For each request, `demand.simulate` scores every possible start time:

    score = (mu + sigma * z) - ln(tariff_j / tariff_wanted) - 0.35 * hours_moved - ln(price_j / tariff_j) / k

- The player books the best-scoring start time with a score of zero or above, if a court is free. Otherwise they're turned away and may join the waitlist.
- Only flexible players consider other start times (up to 2 hours earlier or later). The flexible share ranges from 15% of Corporate Lunch players to 65% of Students (`synth.FLEXIBLE_SHARE`).
- Players who ignore price: pass holders covered for the slot, family-rate bookings, and seeded bookings.
- k is the sensitivity scenario: low = 1.5, mid = 1.0, high = 0.67 (`demand.ELASTICITY_SCENARIOS`).

Willingness to pay per segment (`synth.WTP_PARAMS`, average and spread) and the approximate elasticity each implies:

| Segment | mu, sigma | Approx. elasticity |
|---|---|---|
| Corporate Lunch | 0.60, 0.50 | ~0.4 |
| Club Member | 0.50, 0.40 | ~0.6 |
| Evening Regular | 0.35, 0.40 | ~0.8 |
| Family Weekend | 0.20, 0.35 | ~1.4 |
| Student Off-Peak | 0.00, 0.30 | ~2.7 |

These are design assumptions, not estimated from B4L data. That is why the backtest reports a range across three sensitivities.

## 3. Worked example: where do −0.09 and +0.13 come from?

A student wants a CHF 25 slot. Their personal draw z is −0.3 (chosen for the example: slightly below average).

- Willingness to pay: 0.00 + 0.30 × (−0.3) = **−0.09**. At CHF 25 every other term is zero, so the score stays below zero and they don't book.
- At CHF 22 with mid sensitivity (k = 1.0), the price term is −ln(22/25) ≈ **+0.13**. The score becomes −0.09 + 0.13 = +0.04, so they book.
- At high sensitivity (k = 0.67) the discount adds about +0.19. At low sensitivity (k = 1.5) it adds only about +0.085, which leaves the score at −0.005, so they still don't book.

## 4. How the replay, fill model and backtest fit together

1. **Replays (notebook 03):** re-run the 24 weeks 4 times with random hourly prices, which creates the price variation the real history lacks.
2. **Fill model (notebook 03):** LightGBM learns how many courts a slot fills at a given price, taking into account time, weather and usual fill. A higher price never predicts more bookings. It is registered in Unity Catalog with MLflow.
3. **Backtest (notebook 03c):** for every past slot the model picks the best price within the rules, the 24 weeks are replayed with those prices at low, mid and high sensitivity, and the results are compared with the real tariff history. This gives the revenue range shown in the Pricing impact tab.
4. **Daily pricing (notebook 03b):** the same model suggests prices for the next 7 days. Staff approve or override them in the app, and decisions are logged in Lakebase.

Caveat: the fill model is trained on replays from the same simulator at mid sensitivity. The backtest checks that the pricing logic holds up under the simulator's own assumptions. It cannot show how real players respond.

## 5. How to get these numbers in a real pilot

| Simulator assumption | What to collect | How to estimate |
|---|---|---|
| Price sensitivity (the k range, elasticities) | Real price changes on selected slots, with bookings, fill and revenue | Fill at the test price vs fill at the tariff |
| Willingness to pay per segment | Who saw a slot's price and booked, and who left | Choice model (multinomial logit) |
| Flexibility, cost of moving time | Time searched for vs time booked | Same choice model |
| Demand you can't see today | Turned-away requests, waitlist, phone requests | Counted directly |

**Step 1: randomised price test (8 to 12 weeks)**

- Off-peak only at first: weekday daytime and lunch.
- Small moves (tariff, −10%, −20%), assigned at random by day and hour.
- Same guardrails: passes, family rates, courses and club blocks are never re-priced, and prices are published in advance.
- About 10 lunch slot-hours a week on 16 courts, so several weeks are needed per price level.

**Step 2: log views, not only bookings**

- Ask the booking platform for slot views and searches, the price shown, and the outcome (booked, booked another time, left).
- Log the phone requests reception can't serve.
- If views can't be logged, offer nudges such as "CHF 4 cheaper at 13:00" and measure how often they're taken.

**Step 3 (optional, before the pilot): member survey**

- Price thresholds (Van Westendorp) and trade-off questions (price vs time vs court) to narrow the starting range. What people say in surveys overstates what they do.

**Step 4: feed the results back**

- Replace `WTP_PARAMS`, `FLEXIBLE_SHARE`, `SHIFT_COST_PER_HOUR` and the k range with the measured values.
- Retrain the fill model on real price-test data.
- Rerun `03c`.

**Open question for B4L:** does the booking platform record views and searches, or only completed bookings? This decides whether the full choice model is possible.
