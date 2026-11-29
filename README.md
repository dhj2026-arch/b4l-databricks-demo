# B4L Smart Badminton Center: Databricks demo

A Databricks demo for the [B4L Fondation](https://b4l-fondation.ch/) badminton centre at Malley, Lausanne (16 courts). It turns booking data into utilisation insight, a natural-language Q&A for staff (Genie) and, in Phase 2, revenue-maximising prices with a static vs. dynamic pricing backtest. See [SPEC.md](SPEC.md) for the full specification.

**Phase 1:** synthetic data, the Lakeflow pipeline, the Genie space and a read-only staff app.
**Phase 2:** models, batch scoring, the static vs. dynamic backtest, and price approvals written to Lakebase.
**Phase 3:** read-only UC agent tools (concierge drafts, doubles lobbies), and sponsorship: a separate Sponsor Portal
app plus a commercial *Sponsors* tab in the staff app.

```text
01_generate_synthetic_data  ->  /Volumes/.../b4l_bronze/landing/<table>/  (raw JSON exports: 24 weeks + next 14 days,
                                              deliberate ~1% dirty rows) + b4l_bronze run_info, demo_moments, DQ report
02_lakeflow_etl (SDP)       ->  b4l_bronze   (Auto Loader streaming tables, one per landed feed)
                            ->  b4l_silver   (deduplicated, HMAC-pseudonymised, quarantine)
                            ->  b4l_gold     (court_utilization_hourly, daily_kpis, player_features,
                                              slot_features, sponsor_metrics)
03_train_mlflow_models      ->  b4l_models   (fill_probability_model, player_churn_model,
                                              cancellation_risk_model; alias champion)
03b_batch_score             ->  b4l_gold     (slot_price_recommendations, player_scores,
                                              booking_cancellation_risk)
03c_counterfactual_backtest ->  b4l_gold     (static_vs_dynamic_revenue, slot_demand_curves)
04_setup_lakebase           ->  Lakebase project b4l-ops, database databricks_postgres:
                                b4l_sync.slot_price_recommendations (snapshot synced table),
                                b4l_ops (live_court_slots, matchmaking_lobbies, agent_action_log)
05_agent_bricks_tools       ->  b4l_gold     read-only UC functions get_day_context, apply_dynamic_price_with_guardrails,
                                              trigger_player_concierge, find_doubles_partners, get_open_waitlist
06_setup_genie              ->  Genie space "B4L Smart Badminton Center"
07_setup_sponsors           ->  b4l_gold     (sponsor_contracts, sponsor_delivery_monthly, sponsor_engagement_monthly
                                              with a row filter; sponsor_access mapping)
apps/staff_ops_app          ->  Databricks App "b4l-staff-ops" (heatmap, slots, pricing impact, players, sponsors,
                                Ask Genie)
apps/sponsor_portal_app     ->  Databricks App "b4l-sponsor-portal" (media kit, package calculator, my sponsorship,
                                methodology & privacy)
```

**Lakeflow ingestion and transformation.** The generator plays the source systems (Deciplus, weather, calendar,
sponsorship CRM): it drops each export as raw JSON in the Unity Catalog volume `b4l_bronze.landing`, one folder per
feed, as a scheduled Deciplus export would. The Lakeflow Spark Declarative Pipeline
([`src/02_lakeflow_etl.py`](src/02_lakeflow_etl.py), deployed by
[`resources/b4l_pipeline.pipeline.yml`](resources/b4l_pipeline.pipeline.yml)) then:
- **Bronze:** reads each feed with Auto Loader (`cloudFiles`) into a streaming table with the bronze contract from
  `src/b4l/schemas.py`, plus `_source_file`, `_ingested_at` and `_rescued_data`. The expectation `matches_bronze_contract`
  counts rows that drift from the contract.
- **Silver:** deduplicates, replaces player ids with HMAC pseudonyms, applies 32 data-quality rules
  (`expect`, `expect_or_drop`) and sends invalid bookings to `bookings_quarantine`.
- **Gold:** builds utilisation, KPIs, player and slot features and sponsor metrics as materialized views.

The Lakeflow Job ([`resources/b4l_demo_job.job.yml`](resources/b4l_demo_job.job.yml)) orchestrates everything on
serverless: generate, pipeline (full refresh, since each run replaces the landing files), then Genie, tools and
sponsors in one branch and train, score, Lakebase and backtest in the other. On the reference run, 16 feeds were
ingested with 0 rows off-contract; silver quarantined 39 bad bookings, removed 196 duplicate events and flagged 26
malformed phone numbers. The captured outputs of that run are committed in
[`evidence/run_25222578340324/`](evidence/run_25222578340324/README.md): task states and timings, the pipeline's
event-log metrics per flow (Auto Loader sources, output rows, every expectation's passed and failed records), table
checks, and each notebook task's printed outputs. With real data, only the landing step changes: a Deciplus export or API pull writes to the
same volume.

**Who owns the outcome.** Accountable for the headline (about CHF 50k a year): Dominique, Direction of B4L Fondation.
Proposed lever owners, to confirm with B4L:

| Lever | Owner | Metric they own |
|---|---|---|
| Pricing | Direction, with the reception lead approving prices daily | Court revenue per week, off-peak occupancy |
| Retention | Community and coaching lead | High-risk regulars kept, plays per regular |
| Waitlist backfill | Reception lead | Late cancellations refilled |
| Sponsorship | Partnerships lead | Packages sold, renewals, delivery against promise |

**Models.** The fill model learns how demand reacts to price from simulated price tests: the 24 weeks are replayed
four times with a random price per hour inside the guardrails. Churn uses weekly snapshots of regulars, and
cancellation risk uses each booker's history known at booking time. Each model is validated on the last 4 weeks.
**Scoring** tries every allowed price for each upcoming slot and keeps the one with the highest expected revenue from
courts still to be sold. It stays at the tariff unless the gain is at least 10% (15% at weekends) and never discounts
weekday slots in the 2 hours before the evening tariff: the backtest showed those rules are the only tested set that
gains at every price sensitivity.
**Backtest** replays the 24 weeks with the same players and intents, with each slot at the price the model would have
posted two weeks ahead. Passes, family rates and blocks keep the tariff, and flexible players can move to a cheaper slot
nearby, so the result is net of cannibalisation. It runs at low, mid and high price sensitivity; the staff app's
*Pricing impact* tab shows the range, revenue by tier, occupancy heatmaps and the demand curve behind any upcoming price.
**Lakebase** holds the operational state. `live_court_slots` has one row per court and upcoming start time (16 × 342).
An open court stays at the tariff until staff, in the *Slots & prices* tab, approve the AI price or override it with a
reason, one court at a time. Each decision is one transaction: update the court row and append to `agent_action_log`
with the signed-in user's email. Reruns refresh the recommendation and the booked or blocked state but keep staff
decisions; start times that have passed become `expired`. The app's service principal can only update a court's price,
status and decision columns and insert into the log (no delete). The app writes to Lakebase only, never to Unity Catalog.
**UC functions** are read-only tools: they compute, and the app does any write after a person confirms.
`get_day_context(start_date, n_days)` returns one row per day with opening hours, weather (a forecast for upcoming
days), Vaud public and school holidays, Vaudoise Aréna events and a demand hint that restates the effects built into
the simulator (e.g. rainy weekend about +25%). The staff app shows it as a *Day outlook* above the heatmap and the
slots. `apply_dynamic_price_with_guardrails(slot_id, proposed_price)` returns the price the guardrails allow and why;
the app runs it before writing a manual override. `trigger_player_concierge(player_uuid, trigger_type)` drafts a French
or English message for a waitlist backfill, a doubles match, a Pass Chrono expiry reminder or a CHF 10 stringing
voucher; `find_doubles_partners(player_uuid)` suggests up to 10 active players at the same level and a similar hour;
`get_open_waitlist(start_date, n_days)` lists open waitlist requests. In the *Players* tab staff pick a trigger and a
player, edit the draft and approve it (logged in `agent_action_log`; nothing is sent in this demo), or open a doubles
lobby in `matchmaking_lobbies`: staff set the game length (2 h by default) and pick a court open for the whole game at a
start near the organiser's usual hour (under-filled starts first), can approve the court's AI discount on the spot, and the app drafts an invitation for the organiser
and each invited partner in their language with the court and its live price. The lobby and the invitations are
logged in one transaction, after checking the court is still open at that price. `setup_tools` checks every function against a Python
copy of its rules before granting; the app's service principal has `EXECUTE` on the functions only.

**Sponsorship.** Five fictitious sponsors hold contracts on the sellable assets: a named show court, the Corporate
Lunch League, perimeter banners in a hall, or the bar & shop. Impressions are counted from completed bookings: contacts
(player visits on the court, in the hall or at weekday lunch, or people checked in) times an exposure factor per
package (`src/b4l/sponsorship.py`, labelled as assumptions). The promise in each contract is the media-kit estimate at
signature; engagement is QR-code scans, promo-code redemptions, league matches and event days. Gold cells with fewer
than 10 people are hidden. The **Sponsor Portal** is a separate app with its own service principal, which can read
`gold.sponsor_metrics` (the anonymous media kit) and nothing else. *My sponsorship* is queried with the signed-in
user's token (Databricks Apps user authorization, `sql` scope), and a Unity Catalog row filter
(`gold.sponsor_row_filter`, driven by `gold.sponsor_access`) shows each user only their own sponsor. The demo maps the
job owner to Banque Léman (SP001) and the staff app's service principal to all sponsors (`*`). `setup_sponsors`
checks all of this: the owner reads only SP001, the staff app sees all, an unmapped user and the portal's service
principal see none, and the portal has no access to `player_features`. The portal's *Methodology & privacy* tab runs
the same check live as its service principal. In the staff app, the *Sponsors* tab shows every contract with its
pacing, the contracts behind on delivery, renewals due within 90 days and unsold inventory.

## Deploy and run (FEVM workspace)

```bash
databricks auth login --profile fevm-serverless-stable-yqq46w   # if the token has expired
databricks bundle validate
databricks bundle deploy                                         # job, pipeline, app, Lakebase project
databricks bundle run staff_ops_app                              # deploy and start the staff app
databricks bundle run sponsor_portal_app                         # deploy and start the Sponsor Portal
databricks bundle run b4l_demo_job                               # generate -> pipeline -> Genie, train -> score -> Lakebase, backtest (~10 min)
```

- The Lakebase project `b4l-ops` (Postgres 17, 0.5–2 CU, scales to zero after 5 min) has `prevent_destroy`; `bundle destroy` stops on it.
- `setup_lakebase` grants the app's service principal its table privileges, so deploy the app before the job (or rerun `--only setup_lakebase` afterwards).

- Everything goes into catalog `serverless_stable_yqq46w_catalog`, in schemas `b4l_bronze`, `b4l_silver`, `b4l_gold` and `b4l_models`. Override with `--var catalog=... --var schema_prefix=...`.
- Job parameters:
  - `seed` (default `20261123`).
  - `as_of_date` (default `2026-11-23`, a Monday; set by the bundle variable `as_of_date`). The demo moments are anchored to it. Pass `--var as_of_date=""` to use today in Lausanne, for example on the morning of a demo.
  - `n_players` (default 3000).
  - `secret_scope` (default `b4l`).
- On first run, the generator creates the secret scope `b4l` with a random `pseudonymisation_key`. Keep it: changing the key changes every `player_uuid`. The pipeline reads it with `dbutils.secrets.get` and fails if it is missing.
- `setup_sponsors` maps the job owner to SP001 (widget `demo_sponsor_user`, `demo_sponsor_id`) and grants the Sponsor Portal's service principal; deploy both apps before the job, or rerun `--only setup_sponsors`.
- The app is granted access by the `setup_genie` task. If the app didn't exist yet when the job ran, run `databricks bundle run b4l_demo_job --only setup_genie` after deploying it.

### Capture run evidence

```bash
python3 scripts/capture_run_evidence.py --profile fevm-serverless-stable-yqq46w   # latest successful run, or --run-id
```

Writes `evidence/run_<run_id>/` from the job run, the pipeline event log, Unity Catalog checks and the exported
notebook outputs. The run owner's email, workspace URL and ids are replaced with placeholders; the script fails if
any is left.

### Run the app locally

```bash
cd apps/staff_ops_app
B4L_USE_MOCK=true streamlit run app.py                    # offline, deterministic mock data; decisions kept in memory
DATABRICKS_CONFIG_PROFILE=fevm-serverless-stable-yqq46w DATABRICKS_WAREHOUSE_ID=<id> \
  B4L_LAKEBASE_ENDPOINT=projects/b4l-ops/branches/production/endpoints/primary streamlit run app.py
```

For the Sponsor Portal: `cd apps/sponsor_portal_app && B4L_USE_MOCK=true streamlit run app.py`. Live locally, both
the "app" and the "user" are your own identity, so the access check shows everything readable.

### Tests and data profile

```bash
python -m venv .venv && .venv/bin/pip install numpy pandas pytest   # pyspark is not needed
.venv/bin/python -m pytest -q
.venv/bin/python scripts/profile_synthetic.py                       # calibration printout
```

## The synthetic data

The generator in `src/b4l` runs a deterministic demand simulator. Players have segments, willingness to pay, habits, doubles groups and a lifecycle; then come price-independent booking intents, then court allocation with cancellations, a waitlist and pass wallets. Prices are an explicit input. The published tariff produces the history (the "static world"), and Phase 2 replays the same intents with dynamic prices.

Profile for seed `20261123`, as of 2026-11-23 (history 2026-06-08 to 2026-11-22):

- **Volume:** 3,000 players, about 19.9k bookings (about 810 a week), 64k participant rows, 17k check-ins, 1.3k waitlist entries. Revenue is about CHF 22.5k a week.
- **Occupancy in term time:**

  | Band | Occupancy |
  |---|---|
  | Mon–Thu evening | 90% |
  | Lunch | 73% |
  | Weekend | 81% |
  | Weekday morning | 38% |

  The summer dip runs from 47% in July to 72% in November.
- **Behaviour:** the top 20% of bookers make 59% of bookings. Late cancellations and no-shows are 7.1%. 16% of bookings use pass hours, and 15% use the family rate.
- **Quality gate:** each run logs 30 checks to `b4l_bronze.data_quality_report`: hard rules, statistical checks and the five demo moments. The job fails if a hard rule or demo moment fails. It has been checked across six seed and date combinations from September to March.

### Demo moments (`b4l_bronze.demo_moments`)

1. **Rainy Saturday spike.** The next Saturday at least 2 days ahead has heavy rain forecast and is booking ahead of a usual dry Saturday.
2. **Quiet Tuesday lunch.** The next non-holiday Tuesday, well behind its usual pace: a candidate for a lower price.
3. **Drifting evening regular.** Plays in the last 30 days dropped to 35% of their baseline or less (`churn_risk_rule`).
4. **Likely late cancellation.** An upcoming 19:00 booking by a player with a history of late cancellations, on Thursday when it is 2–4 days ahead (otherwise the nearest weekday evening). That evening gets extra demand so it is full with an open waitlist, and a freed court can go to the next waitlisted player.
5. **Pass Chrono about to expire.** Unused hours expire within 2–10 days.

## Key assumptions (details in SPEC.md)

- **Prices:**
  - Tariffs and opening hours are taken from the website.
  - School and association rates are CHF 20 (not published).
  - Friday from 13:30 uses the weekend rate.
- **Blocks:**
  - Bad'matin on Court_01–04 (Tuesday morning, term).
  - School sessions on Court_09–10 (Tuesday and Thursday 13:30–15:30, term).
  - Club BLA on Court_13–16 (Monday 18–20 in term, Thursday 20–22).
  - Private lessons on Court_16.
- **Capacity:** the rentable grid gives 1,424 court-hours a week. The website quotes 1,368 slots, probably counting slightly different opening edges.
- **Churn rule:** a regular averages at least 2 plays per 30 days over days 31–120 before the snapshot; they are flagged when the last 30 days are at most 35% of that.
- **Data:** all names, companies and contacts are fictitious. Silver and gold contain only HMAC-SHA256 pseudonyms, and sponsor metrics suppress cells with fewer than 10 players.
