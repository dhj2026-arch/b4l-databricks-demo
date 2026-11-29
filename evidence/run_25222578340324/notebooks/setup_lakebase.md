# setup_lakebase

Notebook `04_setup_lakebase` · task run `856548124485665` · SUCCESS · 2026-11-29T19:03:22+00:00 to 2026-11-29T19:04:22+00:00

Outputs exported from the job run. The code is in the repo; each heading quotes the cell's first line.

# 04 · Lakebase operational state

Prepares the Lakebase (Postgres) project `b4l-ops`, declared in `resources/b4l_lakebase.yml` (SPEC.md 5.C):

1. **Synced table** `{prefix}_sync.slot_price_recommendations`: a snapshot copy of the gold recommendations,
   refreshed on every run.
2. **Operational tables** in `{prefix}_ops`: `live_court_slots`, `matchmaking_lobbies`, `agent_action_log`.
3. **Merge** of the recommendations into `live_court_slots`, one row per court and upcoming slot start.
   Open courts stay at the tariff (`proposed`) until staff approve or override them in the staff app; those
   decisions survive reruns. Booked and blocked courts follow the latest bookings; past slots become `expired`.
4. **Grants** for the staff app's service principal: change a court's price and status, append to the action
   log, nothing else.

### Cell 2: `%pip install -q "databricks-sdk>=0.81" "psycopg[binary]>=3.1"`

```text
[43mNote: you may need to restart the kernel using %restart_python or dbutils.library.restartPython() to use updated packages.[0m
```

### Cell 5: `import os`

```text
project=b4l-ops as_of=2026-11-23 schemas=b4l_ops,b4l_sync
```

## 1. Synced table (snapshot of `gold.slot_price_recommendations`)

### Cell 7: `spark.sql(f"CREATE SCHEMA IF NOT EXISTS `{CATALOG}`.`{SYNC}` COMMENT 'Lakebase synced tables (read-o`

```text
Refreshing snapshot: pipeline a5cb585f-5b2d-411a-8d89-eccc7334dd2b, update 136cacc0-99e7-4aed-9f9e-dfc9adf8da27
serverless_stable_yqq46w_catalog.b4l_sync.slot_price_recommendations: SYNCED_TABLE_ONLINE_NO_PENDING_UPDATE Synced table creation succeeded using Delta Live Tables: https://<workspace-host>#joblist/pipelines/a5cb585f-5b2d-411a-8d89-eccc7334dd2b/updates/136cacc0-99e7-4aed-9f9e-dfc9adf8da27.
```

## 2. Operational tables and 3. merge into `live_court_slots`

### Cell 9: `slots = spark.sql(f"SELECT slot_key, slot_start_ts FROM {GOLD}.slot_price_recommendations").toPandas`

```text
{'open': 4342, 'booked': 994, 'blocked': 136}
Synced rows: 342; newly expired: 0
```
| status | court_slots | avg_live_price_chf |
|---|---|---|
| approved | 1 | 28.0 |
| blocked | 136 | 30.01 |
| booked | 994 | 30.81 |
| overridden | 1 | 25.0 |
| proposed | 4340 | 27.2 |

## 4. Grants for the staff app's service principal

### Cell 11: `client_id = w.apps.get(APP_NAME).service_principal_client_id`

```text
b4l-staff-ops (<b4l-staff-ops-service-principal>):
  b4l_ops.agent_action_log: INSERT, SELECT
  b4l_ops.live_court_slots: SELECT
  b4l_ops.matchmaking_lobbies: INSERT, SELECT, UPDATE
  b4l_ops.live_court_slots: UPDATE only on (decided_at, decided_by, decision_reason, dynamic_price_chf, locked, status, updated_at)
```

## Demo slots

### Cell 13: `dm = spark.table(f"{BRONZE}.demo_moments").toPandas()`

| slot_key | court_id | status | base | recommended | live | reason |
|---|---|---|---|---|---|---|
| 2026-11-24T1200 | Court_01 | booked | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_02 | overridden | 32.0 | 28.0 | 25.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_03 | proposed | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_04 | booked | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_05 | booked | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_06 | approved | 32.0 | 28.0 | 28.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_07 | booked | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_08 | proposed | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_09 | proposed | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_10 | booked | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_11 | proposed | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_12 | proposed | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_13 | proposed | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_14 | booked | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_15 | proposed | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-24T1200 | Court_16 | blocked | 32.0 | 28.0 | 32.0 | Price lowered: expected +CHF 15 of new revenue vs the tariff. Within guardrails |
| 2026-11-28T1000 | Court_01 | booked | 25.0 | 25.0 | 25.0 | Best price CHF 33 would add only 9% (minimum 15%); the published tariff is kept |
| 2026-11-28T1000 | Court_02 | booked | 25.0 | 25.0 | 25.0 | Best price CHF 33 would add only 9% (minimum 15%); the published tariff is kept |
| 2026-11-28T1000 | Court_03 | booked | 25.0 | 25.0 | 25.0 | Best price CHF 33 would add only 9% (minimum 15%); the published tariff is kept |
| 2026-11-28T1000 | Court_04 | booked | 25.0 | 25.0 | 25.0 | Best price CHF 33 would add only 9% (minimum 15%); the published tariff is kept |
| 2026-11-28T1000 | Court_05 | booked | 25.0 | 25.0 | 25.0 | Best price CHF 33 would add only 9% (minimum 15%); the published tariff is kept |
| 2026-11-28T1000 | Court_06 | booked | 25.0 | 25.0 | 25.0 | Best price CHF 33 would add only 9% (minimum 15%); the published tariff is kept |
| 2026-11-28T1000 | Court_07 | proposed | 25.0 | 25.0 | 25.0 | Best price CHF 33 would add only 9% (minimum 15%); the published tariff is kept |
| 2026-11-28T1000 | Court_08 | proposed | 25.0 | 25.0 | 25.0 | Best price CHF 33 would add only 9% (minimum 15%); the published tariff is kept |
| 2026-11-28T1000 | Court_09 | proposed | 25.0 | 25.0 | 25.0 | Best price CHF 33 would add only 9% (minimum 15%); the published tariff is kept |

*7 more rows not shown.*
