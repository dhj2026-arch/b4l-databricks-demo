# Estimated running cost

Running the demo for B4L would cost roughly **USD 500-900 a month (about USD 6-11k a year)** at list prices, around 10-20% of the estimated CHF 50k of yearly value. Most of the cost is keeping the apps and the SQL warehouse available; the daily data and model job is cheap.

Measured from the demo workspace's billing system tables (`system.billing.usage`, `system.billing.list_prices`), week of 23-29 November 2026. List prices are for AWS Frankfurt, Enterprise tier, in USD. B4L's actual price depends on their cloud, region, tier and any discount.

## What the demo used this week

| Component | Measured usage | List price | Cost |
|---|---|---|---|
| Daily job and Lakeflow pipeline (generate, ETL, train, score, backtest) | about 1.2-1.7 DBU per run | USD 0.50 per DBU (serverless jobs) | about USD 0.60-0.85 per run |
| Two Databricks Apps (Medium size, running 24/7) | 0.5 DBU an hour each, so 12 DBU a day per app | USD 1.00 per DBU (serverless) | USD 12 a day per app |
| Lakebase (0.5-2 capacity units, suspends after 5 minutes idle) | 0.05-0.15 DBU a day, plus negligible storage | USD 0.63 per DBU | under USD 0.10 a day |
| SQL warehouse | shared starter warehouse (Small) with other demos, so not attributable | USD 0.91 per DBU (serverless SQL) | demo queries ran only 1-7 minutes a day |

The week cost about USD 105 without the warehouse: USD 95 for the apps, USD 8 for jobs and the pipeline, under USD 1 for Lakebase. Development reruns pushed the job cost up.

## Estimated monthly cost for B4L

| Component | Assumption | Per month |
|---|---|---|
| Daily job and pipeline | one run a day | about USD 20-25 |
| Staff app | running during opening hours, about 16 hours a day | about USD 240 (USD 360 if always on) |
| Sponsor portal | weekday office hours only | about USD 110 (USD 360 if always on) |
| SQL warehouse (2X-Small, dedicated) | awake 2-4 hours a day for app queries and Genie | about USD 220-440 |
| Lakebase | from scaling to zero most of the time to always awake at minimum size | about USD 5-75 |
| Storage (Delta tables, models, files) | a few GB | under USD 5 |
| **Total** | | **about USD 600-900** |

## Ways to bring it down to about USD 500 a month

- **Stop the apps when nobody uses them.** Apps are billed per hour while running: a scheduled stop at night, or starting the sponsor portal only when needed, saves the most.
- **Serve the cockpit's reads from Lakebase instead of the warehouse.** The data is already synced there; the warehouse would then only wake for Genie (saves about USD 150-300 a month).
- **Cache app queries for a few minutes and set a short warehouse auto-stop**, so the warehouse isn't woken repeatedly.
- **Set a budget limit and alerts** on the workspace so spending can't creep up.

## Caveats

- Platform costs only. Cloud storage charges are tiny at this size, and people's time for the pilot is not included.
- Real data volumes are similar to the demo (3,000 players, about 810 bookings a week), so the job cost won't change much. What matters is real usage of the apps and the warehouse, which the pilot measures.

**Short answer for the customer:** "Running cost is in the hundreds of francs a month, mostly the apps being available to staff. We'll measure it in the pilot and set a budget cap."
