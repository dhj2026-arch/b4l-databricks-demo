# generate_synthetic_data

Notebook `01_generate_synthetic_data` · task run `839360846254861` · SUCCESS · 2026-11-29T18:57:13+00:00 to 2026-11-29T18:58:12+00:00

Outputs exported from the job run. The code is in the repo; each heading quotes the cell's first line.

# 01 · Synthetic bronze data for the B4L Smart Badminton Center

Simulates 24 weeks of history plus the next 14 days of bookings for the 16 courts at Malley (SPEC.md 4 and 4.1)
and plays the source systems: Deciplus, weather, calendar and the sponsorship CRM. Steps:

1. Create the bronze/silver/gold/models schemas, the `landing` volume and the HMAC pseudonymisation secret if missing.
2. Run the deterministic simulator (`src/b4l`), validate it (hard rules, statistical checks, demo moments).
3. Inject ~1% deliberate defects for the Lakeflow expectations.
4. Drop each source export as raw JSON files in `/Volumes/{catalog}/{prefix}_bronze/landing/<table>/`, the way a
   scheduled Deciplus export would land. The Lakeflow pipeline (02) ingests them with Auto Loader into bronze
   streaming tables. Generator metadata (`run_info`, `demo_moments`, `data_quality_report`) stays as tables.
5. Fail the task if any hard rule or demo moment failed (statistical checks only warn).

### Cell 3: `import os`

```text
catalog=serverless_stable_yqq46w_catalog prefix=b4l seed=20261123 as_of=2026-11-23 players=3000
```

## Schemas and pseudonymisation secret

### Cell 5: `LAYER_COMMENTS = {`

```text
Secret b4l/pseudonymisation_key exists; keeping it so player_uuid values stay stable
```

## Simulate and validate

### Cell 7: `bronze, world, res = generator.generate(SEED, AS_OF, n_players=N_PLAYERS)`

```text
Window 2026-06-08 .. 2026-12-06
  run_info                      1 rows
  courts                       16 rows
  players                   3,000 rows
  corporate_accounts           25 rows
  pass_wallets              1,120 rows
  pass_transactions         6,089 rows
  court_blocks                405 rows
  bookings                 19,915 rows
  booking_participants     64,066 rows
  booking_events           39,479 rows
  waitlist                  1,332 rows
  check_ins                17,098 rows
  weather_lausanne            182 rows
  calendar                    182 rows
  demo_moments                  5 rows
  sponsors                      5 rows
  sponsor_contracts             5 rows
  sponsor_activations       4,253 rows
  data_quality_report          31 rows
```
| run_id | run_ts | check_name | category | passed | observed | expected |
|---|---|---|---|---|---|---|
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | no_double_booking | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | no_booking_during_court_block | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | bookings_within_rentable_hours_on_open_days | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | tier_matches_start_time | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | base_price_matches_tariff | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | static_history_pays_published_tariff | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | hour_pass_bookings_pay_zero_cash | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | check_ins_only_for_completed_bookings | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | every_completed_booking_checked_in | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | late_cancel_and_no_show_billed | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | pass_wallets_never_negative | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | chrono_never_used_after_expiry | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | waitlist_resolutions_consistent | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | participants_match_party_size_and_booker | hard_rule | True | 0 | 0 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | occupancy_evening_mon_thu_term | statistical | True | 0.899 | 0.85-0.97 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | occupancy_lunch_term | statistical | True | 0.73 | 0.6-0.75 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | occupancy_weekday_morning_term | statistical | True | 0.38 | 0.3-0.45 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | occupancy_weekend_term | statistical | True | 0.812 | 0.7-0.9 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | summer_dip_visible | statistical | True | 0.46 | < term 0.636 - 0.05 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | late_cancel_no_show_rate | statistical | True | 0.0717 | 0.06-0.10 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | churn_label_base_rate | statistical | True | 0.0992 | 0.08-0.20 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | activity_skew_top20_share | statistical | True | 0.586 | 0.50-0.70 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | rainy_weekend_demand_lift | statistical | True | 0.249 | >= 0.10 |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | sponsor_monthly_segments_k_anonymous | statistical | True | min=285 | >= 10 per cell |
| 70a47dcf0aa0 | 2026-11-29T18:57:33.000Z | autumn_peak_above_july | statistical | True | {6: 0.634, 7: 0.472, 8: 0.584, 9: 0.674, 10: 0.674, 11: 0.715} | Oct/Nov > Jul + 0.05 |

*6 more rows not shown.*

## Land the source exports, write the generator metadata

### Cell 9: `table_types = {r.table_name: r.table_type for r in spark.sql(`

```text
Wrote `serverless_stable_yqq46w_catalog`.`b4l_bronze`.`run_info`: 1 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/courts: 16 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/players: 3,000 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/corporate_accounts: 25 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/pass_wallets: 1,120 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/pass_transactions: 6,089 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/court_blocks: 405 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/bookings: 19,915 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/booking_participants: 64,066 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/booking_events: 39,479 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/waitlist: 1,332 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/check_ins: 17,098 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/weather_lausanne: 182 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/calendar: 182 rows
Wrote `serverless_stable_yqq46w_catalog`.`b4l_bronze`.`demo_moments`: 5 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/sponsors: 5 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/sponsor_contracts: 5 rows
Landed /Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/sponsor_activations: 4,253 rows
Wrote `serverless_stable_yqq46w_catalog`.`b4l_bronze`.`data_quality_report`: 31 rows
```

## Gate on data quality

### Cell 11: `failed = report[~report["passed"]]`

```text
All hard rules and demo moments passed (31 checks, 0 warnings). run_id=70a47dcf0aa0
```
