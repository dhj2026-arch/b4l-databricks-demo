# setup_sponsors

Notebook `07_setup_sponsors` · task run `459591107625741` · SUCCESS · 2026-11-29T19:01:12+00:00 to 2026-11-29T19:02:12+00:00

Outputs exported from the job run. The code is in the repo; each heading quotes the cell's first line.

# 07 · Sponsor reporting tables and access

Builds the gold tables behind the Sponsor Portal (**My sponsorship**) and the staff app **Sponsors** tab,
and restricts them with a Unity Catalog **row filter**: each signed-in user sees only the sponsor they are
mapped to in `gold.sponsor_access`.

| Table | One row per | Filtered |
|---|---|---|
| `sponsor_contracts` | contract: package, asset, dates, price, promised impressions, renewal flag | yes |
| `sponsor_delivery_monthly` | contract × month: impressions delivered vs promised, cumulative pacing | yes |
| `sponsor_engagement_monthly` | contract × month × activation: QR scans, promo codes, league matches, event days | yes |
| `sponsor_access` | principal → sponsor (`*` = all sponsors) | not readable by sponsors |

Impressions are counted from completed bookings with the assumptions in `src/b4l/sponsorship.py`. Cells
with fewer than 10 people are suppressed (k-anonymity). The Sponsor Portal's own service principal only gets
`SELECT` on `gold.sponsor_metrics` (the media kit); sponsor reporting is read with the signed-in user's token.

### Cell 3: `import os`

```text
App 'b4l-staff-ops' service principal: app-2wkzq9 b4l-staff-ops (<b4l-staff-ops-service-principal>)
App 'b4l-sponsor-portal' service principal: app-2wkzq9 b4l-sponsor-portal (<b4l-sponsor-portal-service-principal>)
demo sponsor user=<user@example.com> -> SP001
```

## Compute the gold tables (from silver)

### Cell 5: `as_of, window_start = spark.sql(f"SELECT as_of_date, window_start FROM {BRONZE}.run_info").first()`

```text
as_of=2026-11-23 window_start=2026-06-08 visits=55,084
sponsor_contracts: 5 rows
sponsor_delivery_monthly: 26 rows
sponsor_engagement_monthly: 35 rows
sponsor_access: 2 rows
```

## Write the tables, the access rule and the row filter

### Cell 7: `TABLE_COMMENTS = {`

```text
Wrote `serverless_stable_yqq46w_catalog`.`b4l_gold`.`sponsor_access`: 2 rows
Wrote `serverless_stable_yqq46w_catalog`.`b4l_gold`.`sponsor_contracts`: 5 rows
OK   row filter on sponsor_contracts
Wrote `serverless_stable_yqq46w_catalog`.`b4l_gold`.`sponsor_delivery_monthly`: 26 rows
OK   row filter on sponsor_delivery_monthly
Wrote `serverless_stable_yqq46w_catalog`.`b4l_gold`.`sponsor_engagement_monthly`: 35 rows
OK   row filter on sponsor_engagement_monthly
```

## Grants

The staff app already has `SELECT` on the gold schema (from `06_setup_genie`); the row filter maps it to all
sponsors. The Sponsor Portal's service principal gets the media kit only.

### Cell 9: `if SPONSOR_SP:`

```text
OK   GRANT USE CATALOG ON CATALOG `serverless_stable_yqq46w_catalog` TO `<b4l-sponsor-portal-service-principal>`
OK   GRANT USE SCHEMA ON SCHEMA `serverless_stable_yqq46w_catalog`.`b4l_gold` TO `<b4l-sponsor-portal-service-principal>`
OK   GRANT SELECT ON TABLE `serverless_stable_yqq46w_catalog`.`b4l_gold`.sponsor_metrics TO `<b4l-sponsor-portal-service-principal>`
```

## Checks

### Cell 11: `failures = []`

```text
OK   <user@example.com> reads only SP001 in sponsor_contracts (saw ['SP001'])
OK   <user@example.com> reads only SP001 in sponsor_delivery_monthly (saw ['SP001'])
OK   <user@example.com> reads only SP001 in sponsor_engagement_monthly (saw ['SP001'])
OK   demo user <user@example.com> -> SP001 only
OK   staff app <b4l-staff-ops-service-principal> -> all sponsors
OK   an unmapped user -> no sponsor
OK   sponsor portal app <b4l-sponsor-portal-service-principal> -> no sponsor reporting rows
OK   sponsor portal on the gold schema: ['USE SCHEMA']
OK   sponsor portal on sponsor_metrics: ['SELECT']
OK   sponsor portal on player_features: no access
```
| sponsor_name | package_label | asset | month | impressions_delivered | impressions_promised | delivery_pct |
|---|---|---|---|---|---|---|
| Banque Léman | Show-court naming rights | Court_01 | 2026-06-01 | 5302.0 | 5060.0 | 1.05 |
| Banque Léman | Show-court naming rights | Court_01 | 2026-07-01 | 5234.0 | 6600.0 | 0.79 |
| Banque Léman | Show-court naming rights | Court_01 | 2026-08-01 | 6424.0 | 6600.0 | 0.97 |
| Banque Léman | Show-court naming rights | Court_01 | 2026-09-01 | 7176.0 | 6600.0 | 1.09 |
| Banque Léman | Show-court naming rights | Court_01 | 2026-10-01 | 7744.0 | 6600.0 | 1.17 |
| Banque Léman | Show-court naming rights | Court_01 | 2026-11-01 | 5872.0 | 4840.0 | 1.21 |
