# Run evidence: b4l_demo_job run 25222578340324

Captured by [`scripts/capture_run_evidence.py`](../../scripts/capture_run_evidence.py) on 2026-11-29. The run owner's email, the workspace URL, workspace id, warehouse id and app service principal ids are replaced with placeholders.

- **Job run:** `25222578340324` · SUCCESS · 2026-11-29T18:57:13+00:00 · 9.5 min · seed `20261123` · as-of `2026-11-23`
- **Lakeflow pipeline update:** `6f9d098e-cc40-4729-ba6d-2bf080b366ba` · COMPLETED · full refresh True
- **Generator data-quality gate:** 31 of 31 checks passed
- **Silver bookings quarantined:** 39
- **Example Auto Loader source file:** `/Volumes/serverless_stable_yqq46w_catalog/b4l_bronze/landing/bookings/part-00000-tid-687344793147587340-042af572-5dfe-4ceb-b2f4-a52597d4c525-12317-1-c000.json`

## Job tasks

| Task | Result | Start (UTC) | Duration |
|---|---|---|---|
| generate_synthetic_data | SUCCESS | 2026-11-29T18:57:13+00:00 | 59 s |
| lakeflow_etl | SUCCESS | 2026-11-29T18:58:12+00:00 | 163 s |
| setup_genie | SUCCESS | 2026-11-29T19:00:56+00:00 | 16 s |
| train_models | SUCCESS | 2026-11-29T19:00:56+00:00 | 99 s |
| setup_sponsors | SUCCESS | 2026-11-29T19:01:12+00:00 | 59 s |
| setup_tools | SUCCESS | 2026-11-29T19:01:12+00:00 | 105 s |
| batch_score | SUCCESS | 2026-11-29T19:02:35+00:00 | 47 s |
| backtest | SUCCESS | 2026-11-29T19:03:22+00:00 | 202 s |
| setup_lakebase | SUCCESS | 2026-11-29T19:03:22+00:00 | 60 s |

## Bronze: Auto Loader ingestion of the landed exports

| Table | Type | Rows | Source files | Rescued rows |
|---|---|---|---|---|
| courts | STREAMING_TABLE | 16 | 1 | 0 |
| players | STREAMING_TABLE | 3000 | 1 | 0 |
| corporate_accounts | STREAMING_TABLE | 25 | 1 | 0 |
| pass_wallets | STREAMING_TABLE | 1120 | 1 | 0 |
| pass_transactions | STREAMING_TABLE | 6089 | 1 | 0 |
| court_blocks | STREAMING_TABLE | 405 | 1 | 0 |
| bookings | STREAMING_TABLE | 19915 | 1 | 0 |
| booking_participants | STREAMING_TABLE | 64066 | 1 | 0 |
| booking_events | STREAMING_TABLE | 39479 | 1 | 0 |
| waitlist | STREAMING_TABLE | 1332 | 1 | 0 |
| check_ins | STREAMING_TABLE | 17098 | 1 | 0 |
| weather_lausanne | STREAMING_TABLE | 182 | 1 | 0 |
| calendar | STREAMING_TABLE | 182 | 1 | 0 |
| sponsors | STREAMING_TABLE | 5 | 1 | 0 |
| sponsor_contracts | STREAMING_TABLE | 5 | 1 | 0 |
| sponsor_activations | STREAMING_TABLE | 4253 | 1 | 0 |

## Lakeflow pipeline flows (event log)

| Flow | Output rows | Dropped | Expectations |
|---|---|---|---|
| b4l_bronze.booking_events | 39479 | 0 | matches_bronze_contract: 39479 passed, 0 failed |
| b4l_bronze.booking_participants | 64066 | 0 | matches_bronze_contract: 64066 passed, 0 failed |
| b4l_bronze.bookings | 19915 | 0 | matches_bronze_contract: 19915 passed, 0 failed |
| b4l_bronze.calendar | 182 | 0 | matches_bronze_contract: 182 passed, 0 failed |
| b4l_bronze.check_ins | 17098 | 0 | matches_bronze_contract: 17098 passed, 0 failed |
| b4l_bronze.corporate_accounts | 25 | 0 | matches_bronze_contract: 25 passed, 0 failed |
| b4l_bronze.court_blocks | 405 | 0 | matches_bronze_contract: 405 passed, 0 failed |
| b4l_bronze.courts | 16 | 0 | matches_bronze_contract: 16 passed, 0 failed |
| b4l_bronze.pass_transactions | 6089 | 0 | matches_bronze_contract: 6089 passed, 0 failed |
| b4l_bronze.pass_wallets | 1120 | 0 | matches_bronze_contract: 1120 passed, 0 failed |
| b4l_bronze.players | 3000 | 0 | matches_bronze_contract: 3000 passed, 0 failed |
| b4l_bronze.sponsor_activations | 4253 | 0 | matches_bronze_contract: 4253 passed, 0 failed |
| b4l_bronze.sponsor_contracts | 5 | 0 | matches_bronze_contract: 5 passed, 0 failed |
| b4l_bronze.sponsors | 5 | 0 | matches_bronze_contract: 5 passed, 0 failed |
| b4l_bronze.waitlist | 1332 | 0 | matches_bronze_contract: 1332 passed, 0 failed |
| b4l_bronze.weather_lausanne | 182 | 0 | matches_bronze_contract: 182 passed, 0 failed |
| b4l_gold.court_utilization_hourly | 37376 | 0 | - |
| b4l_gold.daily_kpis | 182 | 0 | - |
| b4l_gold.player_features | 3000 | 0 | - |
| b4l_gold.slot_features | 4437 | 0 | - |
| b4l_gold.sponsor_metrics | 120 | 0 | - |
| b4l_silver.booking_events | 39283 | 0 | valid_event_type: 39283 passed, 0 failed; single_delivery: 39087 passed, 196 failed; on_time_ingestion: 39029 passed, 254 failed |
| b4l_silver.booking_participants | 64066 | 0 | has_player_uuid: 64066 passed, 0 failed; known_booking: 64066 passed, 0 failed |
| b4l_silver.bookings | 19876 | 39 | valid_status: 19915 passed, 0 failed; valid_party_size: 19895 passed, 20 failed; has_booker: 19915 passed, 0 failed; positive_duration: 19915 passed, 0 failed; known_court: 19896 passed, 19 failed; start_before_end: 19915 passed, 0 failed |
| b4l_silver.bookings_quarantine | 39 | 0 | - |
| b4l_silver.calendar | 182 | 0 | valid_day_type: 182 passed, 0 failed; has_date: 182 passed, 0 failed |
| b4l_silver.check_ins | 17098 | 0 | known_booking: 17098 passed, 0 failed; positive_persons: 17098 passed, 0 failed |
| b4l_silver.corporate_accounts | 25 | 0 | has_account_id: 25 passed, 0 failed |
| b4l_silver.court_blocks | 405 | 0 | valid_block_window: 405 passed, 0 failed |
| b4l_silver.courts | 16 | 0 | has_court_id: 16 passed, 0 failed |
| b4l_silver.pass_wallets | 1120 | 0 | has_player_uuid: 1120 passed, 0 failed; non_negative_balance: 1120 passed, 0 failed |
| b4l_silver.players | 3000 | 0 | valid_phone_format: 2974 passed, 26 failed; has_player_uuid: 3000 passed, 0 failed; valid_email_format: 2922 passed, 78 failed |
| b4l_silver.sponsor_activations | 4253 | 0 | known_activation_type: 4253 passed, 0 failed |
| b4l_silver.sponsor_contracts | 5 | 0 | valid_contract_dates: 5 passed, 0 failed; known_package: 5 passed, 0 failed |
| b4l_silver.sponsors | 5 | 0 | has_sponsor_id: 5 passed, 0 failed |
| b4l_silver.waitlist | 1332 | 0 | has_player_uuid: 1332 passed, 0 failed; valid_party_size: 1332 passed, 0 failed; valid_window: 1332 passed, 0 failed |
| b4l_silver.weather | 182 | 0 | has_date: 182 passed, 0 failed |

## Gold row counts

| Table | Rows |
|---|---|
| court_utilization_hourly | 37376 |
| daily_kpis | 182 |
| player_features | 3000 |
| slot_features | 4437 |
| sponsor_metrics | 120 |
| slot_price_recommendations | 342 |
| player_scores | 1895 |
| booking_cancellation_risk | 469 |
| static_vs_dynamic_revenue | 288 |
| slot_demand_curves | 6644 |

## Notebook outputs

- [generate_synthetic_data](notebooks/generate_synthetic_data.md)
- [setup_genie](notebooks/setup_genie.md)
- [train_models](notebooks/train_models.md)
- [setup_sponsors](notebooks/setup_sponsors.md)
- [setup_tools](notebooks/setup_tools.md)
- [batch_score](notebooks/batch_score.md)
- [backtest](notebooks/backtest.md)
- [setup_lakebase](notebooks/setup_lakebase.md)

Raw data: [job_run.json](job_run.json), [pipeline_update.json](pipeline_update.json), [table_checks.json](table_checks.json).
