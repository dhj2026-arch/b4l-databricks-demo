# setup_tools

Notebook `05_agent_bricks_tools` · task run `493799254365970` · SUCCESS · 2026-11-29T19:01:12+00:00 to 2026-11-29T19:02:58+00:00

Outputs exported from the job run. The code is in the repo; each heading quotes the cell's first line.

# 05 · Read-only Unity Catalog functions (agent tools)

UC functions cannot write to tables: they compute an answer, and the staff app does any write (to Lakebase)
after a person confirms. This notebook creates the functions, checks them, and grants the staff app
`EXECUTE` on each one.

| Function | Returns |
|---|---|
| `get_day_context(start_date, n_days)` | One row per day: opening hours, weather, Vaud public and school holidays, Vaudoise Aréna events and a demand hint |
| `apply_dynamic_price_with_guardrails(slot_id, proposed_price)` | Final price, rule and reason (CHF 18–42, ±40%, whole francs; past and fully booked slots keep the tariff) |
| `trigger_player_concierge(player_uuid, trigger_type)` | A French or English draft message: waitlist backfill, doubles match, Pass Chrono expiry, retention voucher |
| `find_doubles_partners(player_uuid)` | Up to 10 active players at the same level whose usual start hour is within 2 h |
| `get_open_waitlist(start_date, n_days)` | Open waitlist requests, to pick whom to offer a freed court |

The definitions live in `src/b4l/day_context.py` and `src/b4l/agent_tools.py`. Each function is checked
against its Python twin before the grants.

### Cell 3: `import os`

```text
catalog=serverless_stable_yqq46w_catalog schema_prefix=b4l function=`serverless_stable_yqq46w_catalog`.`b4l_gold`.get_day_context
```

## `get_day_context`

### Cell 5: `spark.sql(dc.function_sql(CATALOG, SCHEMA_PREFIX))`

```text
182 of 182 days returned; 0 demand hints differ from src/b4l/day_context.py
```

### Cell 6: `as_of = spark.sql(f"SELECT max(as_of_date) FROM `{CATALOG}`.`{SCHEMA_PREFIX}_gold`.player_features")`

| date | day_name | day_type | opening_hours | condition | temp_mean_c | temp_max_c | precip_mm | is_rainy | is_forecast | public_holiday | school_holiday | arena_event | demand_hint |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-23 | Monday | weekday | 08:00-22:00 | cloudy | 7.7 | 11.2 | 0.4 | False | True | None | None | False | Normal day |
| 2026-11-24 | Tuesday | weekday | 08:00-22:00 | cloudy | 4.8 | 10.4 | 0.2 | False | True | None | None | False | Bad'matin 09:30-11:00 blocks Courts 1-4 |
| 2026-11-25 | Wednesday | weekday | 08:00-22:00 | sunny | 4.0 | 8.6 | 0.2 | False | True | None | None | False | Normal day |
| 2026-11-26 | Thursday | weekday | 08:00-22:00 | rain | 5.2 | 9.4 | 11.2 | True | True | None | None | False | Rain: slightly busier than usual (about +5-8%) |
| 2026-11-27 | Friday | weekday | 08:00-22:00 | rain | 7.7 | 9.4 | 2.1 | True | True | None | None | False | Rain: slightly busier than usual (about +5-8%) |
| 2026-11-28 | Saturday | weekend_holiday | 09:30-19:00 | rain | 2.6 | 4.6 | 14.2 | True | True | None | None | True | Rainy weekend: expect busier courts than usual (about +25%); players book earlier · Event at the Vaudoise Aréna: evening demand a little lower (about -7%), parking busier |
| 2026-11-29 | Sunday | weekend_holiday | 09:30-19:00 | rain | 4.8 | 6.1 | 10.5 | True | True | None | None | False | Rainy weekend: expect busier courts than usual (about +25%); players book earlier |
| 2026-11-30 | Monday | weekday | 08:00-22:00 | cloudy | 5.0 | 8.6 | 0.3 | False | True | None | None | False | Normal day |
| 2026-12-01 | Tuesday | weekday | 08:00-22:00 | sunny | -1.4 | 3.0 | 0.1 | False | True | None | None | False | Bad'matin 09:30-11:00 blocks Courts 1-4 |
| 2026-12-02 | Wednesday | weekday | 08:00-22:00 | cloudy | 0.2 | 3.1 | 0.1 | False | True | None | None | False | Normal day |
| 2026-12-03 | Thursday | weekday | 08:00-22:00 | sunny | -0.7 | 4.8 | 0.5 | False | True | None | None | False | Normal day |
| 2026-12-04 | Friday | weekday | 08:00-22:00 | sunny | 0.1 | 5.3 | 0.4 | False | True | None | None | False | Normal day |
| 2026-12-05 | Saturday | weekend_holiday | 09:30-19:00 | rain | 2.6 | 5.8 | 9.8 | True | True | None | None | False | Rainy weekend: expect busier courts than usual (about +25%); players book earlier |
| 2026-12-06 | Sunday | weekend_holiday | 09:30-19:00 | sunny | 4.0 | 7.4 | 0.6 | False | True | None | None | False | Normal day |

## Staff action tools
Each check calls the function in SQL and compares the result with `src/b4l/agent_tools.py`.

### Cell 8: `for name, stmt in at.all_function_sql(CATALOG, SCHEMA_PREFIX).items():`

```text
created `serverless_stable_yqq46w_catalog`.`b4l_gold`.apply_dynamic_price_with_guardrails
created `serverless_stable_yqq46w_catalog`.`b4l_gold`.trigger_player_concierge
created `serverless_stable_yqq46w_catalog`.`b4l_gold`.find_doubles_partners
created `serverless_stable_yqq46w_catalog`.`b4l_gold`.get_open_waitlist
guardrails: 360 cases, 0 mismatches
concierge: 50 calls, 0 mismatches
doubles partners: 10 players, 0 mismatches; open waitlist requests: 43
```

### Cell 9: `example = pick[at.RETENTION_VOUCHER][0] if pick[at.RETENTION_VOUCHER] else players["player_uuid"].il`

| player_uuid | trigger_type | language | eligible | message | note |
|---|---|---|---|---|---|
| 7b14f2d16d8e4dde5de7218418a8613793f20c547aa56e3273b83e4332ef02b7 | retention_voucher | fr | True | Bonjour, vous nous manquez sur les terrains ! Voici un bon de CHF 10 pour le cordage de votre raquette chez B4L, valable jusqu'au mer. 23 déc. 2026. Présentez ce message à l'accueil. - B4L Fondation | None |
| slot_key | tier | base_price_chf | proposed_price_chf | final_price_chf | applied_rule | reason |
|---|---|---|---|---|---|---|
| 2026-11-23T0800 | Day | 25.0 | 45.0 | 35.0 | ceiling | Capped at the ceiling of CHF 35.00 |

## Grant the staff app `EXECUTE`
`USE CATALOG` and `USE SCHEMA` on gold come from `06_setup_genie`.

### Cell 11: `try:`

```text
OK   GRANT EXECUTE ON FUNCTION `serverless_stable_yqq46w_catalog`.`b4l_gold`.get_day_context TO `<b4l-staff-ops-service-principal>`
OK   GRANT EXECUTE ON FUNCTION `serverless_stable_yqq46w_catalog`.`b4l_gold`.apply_dynamic_price_with_guardrails TO `<b4l-staff-ops-service-principal>`
OK   GRANT EXECUTE ON FUNCTION `serverless_stable_yqq46w_catalog`.`b4l_gold`.trigger_player_concierge TO `<b4l-staff-ops-service-principal>`
OK   GRANT EXECUTE ON FUNCTION `serverless_stable_yqq46w_catalog`.`b4l_gold`.find_doubles_partners TO `<b4l-staff-ops-service-principal>`
OK   GRANT EXECUTE ON FUNCTION `serverless_stable_yqq46w_catalog`.`b4l_gold`.get_open_waitlist TO `<b4l-staff-ops-service-principal>`
```
| function | privilege |
|---|---|
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.get_day_context | EXECUTE |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.get_day_context | MANAGE |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.get_day_context | READ METADATA |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.get_day_context | READ METADATA |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.apply_dynamic_price_with_guardrails | EXECUTE |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.apply_dynamic_price_with_guardrails | MANAGE |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.apply_dynamic_price_with_guardrails | READ METADATA |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.apply_dynamic_price_with_guardrails | READ METADATA |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.trigger_player_concierge | EXECUTE |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.trigger_player_concierge | MANAGE |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.trigger_player_concierge | READ METADATA |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.trigger_player_concierge | READ METADATA |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.find_doubles_partners | EXECUTE |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.find_doubles_partners | MANAGE |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.find_doubles_partners | READ METADATA |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.find_doubles_partners | READ METADATA |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.get_open_waitlist | EXECUTE |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.get_open_waitlist | MANAGE |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.get_open_waitlist | READ METADATA |
| `serverless_stable_yqq46w_catalog`.`b4l_gold`.get_open_waitlist | READ METADATA |
