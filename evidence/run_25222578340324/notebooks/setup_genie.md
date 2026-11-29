# setup_genie

Notebook `06_setup_genie` · task run `723344170476656` · SUCCESS · 2026-11-29T19:00:56+00:00 to 2026-11-29T19:01:12+00:00

Outputs exported from the job run. The code is in the repo; each heading quotes the cell's first line.

# 06 · Genie space on the B4L gold tables

Creates or updates (matched by title) the **B4L Smart Badminton Center** Genie space on the five gold
tables, with French/English instructions, synonyms, 10 sample questions and example SQL. Then grants the
`b4l-staff-ops` app service principal read access to the gold schema and `CAN_RUN` on the space.
The space definition lives in `src/b4l/genie_space.py`; see `GENIE_SETUP.md` at the repo root.

### Cell 3: `import os`

```text
catalog=serverless_stable_yqq46w_catalog schema_prefix=b4l warehouse_id=<warehouse-id>
Tables:
  serverless_stable_yqq46w_catalog.b4l_gold.court_utilization_hourly
  serverless_stable_yqq46w_catalog.b4l_gold.daily_kpis
  serverless_stable_yqq46w_catalog.b4l_gold.player_features
  serverless_stable_yqq46w_catalog.b4l_gold.slot_features
  serverless_stable_yqq46w_catalog.b4l_gold.sponsor_metrics
```

## Create or update the space
Uses `w.genie.create_space` / `update_space` / `list_spaces` when the installed SDK has them, otherwise
the same REST endpoints through `w.api_client.do`.

### Cell 5: `def list_spaces() -> list[dict]:`

```text
Genie space updated: 01f1e7457850137c85e4dcdb871b7e32
https://<workspace-host>/genie/rooms/01f1e7457850137c85e4dcdb871b7e32
```

## Grant the staff app service principal
`USE CATALOG`, `USE SCHEMA` and `SELECT` on the gold schema (through the SQL warehouse) plus `CAN_RUN` on
the space. The warehouse `CAN_USE` comes from the app's `sql-warehouse` resource.

### Cell 7: `def run_sql(statement: str) -> None:`

```text
App 'b4l-staff-ops' service principal: app-2wkzq9 b4l-staff-ops (<b4l-staff-ops-service-principal>)
OK   GRANT USE CATALOG ON CATALOG `serverless_stable_yqq46w_catalog` TO `<b4l-staff-ops-service-principal>`
OK   GRANT USE SCHEMA ON SCHEMA `serverless_stable_yqq46w_catalog`.`b4l_gold` TO `<b4l-staff-ops-service-principal>`
OK   GRANT SELECT ON SCHEMA `serverless_stable_yqq46w_catalog`.`b4l_gold` TO `<b4l-staff-ops-service-principal>`
OK   CAN_RUN on Genie space 01f1e7457850137c85e4dcdb871b7e32 for <b4l-staff-ops-service-principal>
```
