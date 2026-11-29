# batch_score

Notebook `03b_batch_score` · task run `999350068291245` · SUCCESS · 2026-11-29T19:02:35+00:00 to 2026-11-29T19:03:22+00:00

Outputs exported from the job run. The code is in the repo; each heading quotes the cell's first line.

# 03b · Batch scoring: price recommendations, churn scores, cancellation risk

Loads the three `champion` models from `{prefix}_models` and writes three gold tables for the staff app,
Genie and (in step 4) the Lakebase synced table:

| Table | One row per | What it says |
|---|---|---|
| `slot_price_recommendations` | upcoming slot (date + start time) | recommended price, rule applied, expected fill and revenue vs the tariff |
| `player_scores` | regular player | churn probability, risk band, suggested retention action |
| `booking_cancellation_risk` | upcoming booking | late-cancellation / no-show probability, open waitlist matches |

**How a price is chosen.** For each upcoming slot, every price in the tier's guardrail range (CHF 1 steps) is
tried. Courts already booked keep their locked price, so only courts still expected to sell earn the new price:
expected new revenue = price × (predicted courts booked − courts already booked). The best price is kept only if it
beats the tariff by at least 10% (15% at weekends), and weekday slots in the 2 hours before the evening tariff are
never discounted (the 03c backtest showed those discounts pull players from full evenings). Otherwise the
published tariff stays. Prices never leave CHF 18–42 or ±40%.

### Cell 2: `%pip install -q lightgbm==4.5.0 "mlflow-skinny[databricks]>=2.16,<4"`

```text
[43mNote: you may need to restart the kernel using %restart_python or dbutils.library.restartPython() to use updated packages.[0m
```

### Cell 5: `import os`

```text
as_of=2026-11-23
```

## Slot price recommendations

### Cell 7: `fill_model, fill_version = champion("fill_probability_model")`

*Rich output (chart or HTML) not captured as text.*
```text
Wrote `serverless_stable_yqq46w_catalog`.`b4l_gold`.`slot_price_recommendations`: 342 rows
```
| tier | applied_rule | slots | avg_price | avg_change_pct | uplift_chf |
|---|---|---|---|---|---|
| Day | keep_tariff | 47 | 25.0 | 0.0 | 0.0 |
| Day | within_bounds | 79 | 19.33 | -0.23 | 1551.79 |
| Evening | keep_tariff | 23 | 35.0 | 0.0 | 0.0 |
| Evening | within_bounds | 49 | 32.06 | -0.08 | 955.99 |
| Lunch | keep_tariff | 8 | 32.0 | 0.0 | 0.0 |
| Lunch | within_bounds | 32 | 27.09 | -0.15 | 683.1 |
| Weekend | keep_tariff | 50 | 25.0 | 0.0 | 0.0 |
| Weekend | within_bounds | 54 | 25.83 | 0.03 | 1513.63 |

## Player churn scores (regulars)

### Cell 9: `churn_model, churn_version = champion("player_churn_model")`

*Rich output (chart or HTML) not captured as text.*
```text
Wrote `serverless_stable_yqq46w_catalog`.`b4l_gold`.`player_scores`: 1,895 rows
```
| churn_risk_band | players | avg_probability | already_dropped |
|---|---|---|---|
| high | 111 | 0.5544031223446163 | 0.8558558558558559 |
| low | 1579 | 0.05133314892303045 | 0.02786573780873971 |
| medium | 205 | 0.21256135308307567 | 0.23902439024390243 |

## Booking cancellation risk (upcoming bookings)

### Cell 11: `cancel_model, cancel_version = champion("cancellation_risk_model")`

*Rich output (chart or HTML) not captured as text.*
```text
Wrote `serverless_stable_yqq46w_catalog`.`b4l_gold`.`booking_cancellation_risk`: 469 rows
```
| risk_band | bookings | avg_probability | with_waitlist |
|---|---|---|---|
| high | 47 | 0.24396037451410527 | 19 |
| low | 342 | 0.046597100492587695 | 106 |
| medium | 80 | 0.10306614014198694 | 19 |

## Demo moments check

The quiet Tuesday lunch, the rainy Saturday, the drifting regular and the likely late canceller, as scored.
Player ids are pseudonymised here with the same key as the pipeline (the key is never printed).

### Cell 13: `key = dbutils.secrets.get(SECRET_SCOPE, "pseudonymisation_key")`

```text
Quiet Tuesday lunch
```
| slot_key | tier | base_price_chf | courts_available | booked_courts_now | hist_fill_rate_4w | recommended_price_chf | applied_rule | expected_fill_at_base | expected_fill_at_recommended | expected_revenue_uplift_chf | reason |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-24T1200 | Lunch | 32.0 | 15 | 1 | 0.640625 | 28.0 | within_bounds | 0.3142081663353629 | 0.3849480469646268 | 14.858259884169087 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
```text
Rainy Saturday spike
```
| slot_key | tier | base_price_chf | courts_available | booked_courts_now | hist_fill_rate_4w | recommended_price_chf | applied_rule | expected_fill_at_base | expected_fill_at_recommended | expected_revenue_uplift_chf | reason |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-28T1000 | Weekend | 25.0 | 16 | 6 | 0.546875 | 25.0 | keep_tariff | 0.6016955995527721 | 0.6016955995527721 | 0.0 | Best price CHF 33 would add only 9% (minimum 15%); the published tariff is kept |
```text
Drifting evening regular
  rank 72 of 1,895 regulars
```
| churn_probability | churn_risk_band | plays_last_30d | avg_monthly_plays_baseline | suggested_action |
|---|---|---|---|---|
| 0.4505540114657765 | high | 2 | 19.0 | Retention offer: CHF 10 stringing voucher or a doubles invite with usual partners |
```text
Likely late cancellation, waitlist backfill
  rank 11 of 469 upcoming bookings
```
| booking_id | court_id | start_ts | booker_prior_bookings | booker_prior_late_rate | late_cancel_probability | risk_band | open_waitlist_matches | suggested_action |
|---|---|---|---|---|---|---|---|---|
| B019160 | Court_05 | 2026-11-26T19:00:00.000Z | 11 | 0.7272727272727273 | 0.2889582164320596 | high | 5 | Confirm with the booker 24 h before; line up the next waitlisted player |
