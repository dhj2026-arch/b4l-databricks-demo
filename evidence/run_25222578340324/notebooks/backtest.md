# backtest

Notebook `03c_counterfactual_backtest` · task run `209284892885942` · SUCCESS · 2026-11-29T19:03:22+00:00 to 2026-11-29T19:06:44+00:00

Outputs exported from the job run. The code is in the repo; each heading quotes the cell's first line.

# 03c · Static vs dynamic pricing backtest

What would the last 24 weeks have earned with dynamic prices? (SPEC.md 5.F)

| Table | One row per | What it says |
|---|---|---|
| `static_vs_dynamic_revenue` | week × tier × price sensitivity | revenue, occupancy, turned-away requests at the tariff vs with dynamic prices |
| `slot_demand_curves` | upcoming slot × candidate price | expected courts and revenue at each price (the curve behind each recommendation) |

**Method.** The simulator from notebook 01 is replayed over the same 24 weeks with the same players, booking
intents, weather and random draws; only the prices change. Each slot gets the price the fill model would have
recommended two weeks ahead (nothing booked yet, last 4 weeks' fill known). Pass-hour and family-rate bookings,
courses and club blocks keep their tariff. Flexible players can move to a cheaper slot nearby, so a discount
that only pulls players away from another slot shows up as a loss there. Because nobody knows how price-sensitive
B4L players really are, the replay runs at three sensitivities and the result is a range, to be confirmed by a pilot.

### Cell 2: `%pip install -q lightgbm==4.5.0 "mlflow-skinny[databricks]>=2.16,<4"`

```text
[43mNote: you may need to restart the kernel using %restart_python or dbutils.library.restartPython() to use updated packages.[0m
```

### Cell 5: `import os`

```text
{"ts": "2026-11-29 19:03:40.131", "level": "WARNING", "logger": "pyspark.sql.connect.logging", "msg": "Effective usage policy for this session is cct.Cihqb2JzLzI5Mzk0MDU4MTEwNzUwMi9ydW5zLzI1MjIyNTc4MzQwMzI0EAEgATIkMDFhMjI4YWUtODliOC03ZDg2LWE4ZWQtODE2NWY4MzM0ZDQ2OiRjMmZiYWUzYS02MzYyLTM5ZTItYmNkMS0zNjU4MTNjOTliNDBKDAjo7LHYBhCAnLenA1ACWAFgAWi048qdgMWjDYgBAA==.", "context": {}}
{"ts": "2026-11-29 19:03:40.131", "level": "WARNING", "logger": "pyspark.sql.connect.logging", "msg": "Effective usage policy for this session is cct.Cihqb2JzLzI5Mzk0MDU4MTEwNzUwMi9ydW5zLzI1MjIyNTc4MzQwMzI0EAEgATIkMDFhMjI4YWUtODliOC03ZDg2LWE4ZWQtODE2NWY4MzM0ZDQ2OiRjMmZiYWUzYS02MzYyLTM5ZTItYmNkMS0zNjU4MTNjOTliNDBKDAjo7LHYBhCAnLenA1ACWAFgAWi048qdgMWjDYgBAA==.", "context": {}}
{"ts": "2026-11-29 19:03:40.131", "level": "WARNING", "logger": "pyspark.sql.connect.logging", "msg": "Effective usage policy for this session is cct.Cihqb2JzLzI5Mzk0MDU4MTEwNzUwMi9ydW5zLzI1MjIyNTc4MzQwMzI0EAEgATIkMDFhMjI4YWUtODliOC03ZDg2LWE4ZWQtODE2NWY4MzM0ZDQ2OiRjMmZiYWUzYS02MzYyLTM5ZTItYmNkMS0zNjU4MTNjOTliNDBKDAjo7LHYBhCAnLenA1ACWAFgAWi048qdgMWjDYgBAA==.", "context": {}}
```
*Rich output (chart or HTML) not captured as text.*
```text
seed=20261123 as_of=2026-11-23 fill_probability_model v7
```

## Static world (what happened) and the dynamic prices it would have had

### Cell 7: `world = synth.build_world(SEED, AS_OF, N_PLAYERS)`

```text
Rebuilt world matches bronze: 19,876 bookings
Pricing policy: protect_evening_weekend PricingPolicy(min_gain_pct=0.1, min_gain_pct_by_tier={'Weekend': 0.15}, no_discount_hours_before_evening=2.0, no_discount_hours_before_lunch=0.0, no_discount_tiers=frozenset())
```
| tier | applied_rule | slots | avg_price | avg_change_pct |
|---|---|---|---|---|
| Day | keep_tariff | 547 | 25.0 | 0.0 |
| Day | within_bounds | 951 | 18.938 | -0.242 |
| Evening | keep_tariff | 447 | 35.0 | 0.0 |
| Evening | within_bounds | 408 | 38.4 | 0.097 |
| Lunch | keep_tariff | 197 | 32.0 | 0.0 |
| Lunch | within_bounds | 279 | 30.348 | -0.052 |
| Weekend | keep_tariff | 676 | 25.0 | 0.0 |
| Weekend | within_bounds | 590 | 21.381 | -0.145 |

## Replay the 24 weeks with dynamic prices at low, mid and high price sensitivity

### Cell 9: `grid = backtest.dynamic_price_grid(world, decisions)`

```text
Wrote `serverless_stable_yqq46w_catalog`.`b4l_gold`.`static_vs_dynamic_revenue`: 288 rows
```
| elasticity_scenario | static_revenue_per_week_chf | dynamic_revenue_per_week_chf | revenue_change_per_week_chf | revenue_change_pct | offpeak_occupancy_change_pts | share_slots_repriced |
|---|---|---|---|---|---|---|
| high | 22552.3429 | 22770.1867 | 217.8438 | 0.0097 | 6.4379 | 0.5441 |
| low | 22552.3429 | 22807.3738 | 255.0308 | 0.0113 | 3.2318 | 0.5441 |
| mid | 22552.3429 | 22774.6596 | 222.3167 | 0.0099 | 4.7641 | 0.5441 |
| elasticity_scenario | tier | static_chf | dynamic_chf | change_chf | static_occ | dynamic_occ | avg_price_change |
|---|---|---|---|---|---|---|---|
| high | Day | 121289.6 | 129500.42 | 8210.82 | 0.445 | 0.541 | -0.154 |
| high | Evening | 195514.36 | 198703.89 | 3189.53 | 0.826 | 0.808 | 0.047 |
| high | Lunch | 64374.61 | 60795.14 | -3579.47 | 0.581 | 0.546 | -0.03 |
| high | Weekend | 160077.66 | 157485.03 | -2592.63 | 0.666 | 0.694 | -0.069 |
| low | Day | 121289.6 | 120260.38 | -1029.22 | 0.445 | 0.491 | -0.154 |
| low | Evening | 195514.36 | 206361.07 | 10846.71 | 0.826 | 0.82 | 0.047 |
| low | Lunch | 64374.61 | 64071.76 | -302.85 | 0.581 | 0.568 | -0.03 |
| low | Weekend | 160077.66 | 156683.76 | -3393.9 | 0.666 | 0.678 | -0.069 |
| mid | Day | 121289.6 | 124144.25 | 2854.65 | 0.445 | 0.514 | -0.154 |
| mid | Evening | 195514.36 | 202125.73 | 6611.37 | 0.826 | 0.814 | 0.047 |
| mid | Lunch | 64374.61 | 62686.02 | -1688.59 | 0.581 | 0.559 | -0.03 |
| mid | Weekend | 160077.66 | 157635.83 | -2441.83 | 0.666 | 0.687 | -0.069 |

## Do the off-peak discounts pay for themselves?

Off-peak (Day, Lunch) and peak (Evening, Weekend) prices are switched on separately, so the effect of each,
including players moving between slots, is visible on its own. Not written to a table.

### Cell 11: `rows = []`

| repriced | scenario | total_change_chf | Day_change_chf | Weekend_change_chf | Lunch_change_chf | Evening_change_chf |
|---|---|---|---|---|---|---|
| off-peak only | low | -1304.0 | -1048.0 | -117.0 | -99.0 | -40.0 |
| off-peak only | mid | 1436.0 | 3159.0 | -348.0 | -1336.0 | -40.0 |
| off-peak only | high | 5192.0 | 8588.0 | -336.0 | -3055.0 | -5.0 |
| peak only | low | 7409.0 | 21.0 | -3422.0 | -68.0 | 10879.0 |
| peak only | mid | 3518.0 | -385.0 | -2164.0 | -460.0 | 6528.0 |
| peak only | high | -106.0 | -550.0 | -2226.0 | -523.0 | 3193.0 |
| all tiers | low | 6121.0 | -1029.0 | -3394.0 | -303.0 | 10847.0 |
| all tiers | mid | 5336.0 | 2855.0 | -2442.0 | -1689.0 | 6611.0 |
| all tiers | high | 5228.0 | 8211.0 | -2593.0 | -3579.0 | 3190.0 |

## Pricing rule variants

The same replay for each rule set in `scoring.POLICY_VARIANTS` (higher minimum gain, no discounts just before
the evening, stricter weekends, no lunch discounts). The default policy is the one written above.

### Cell 13: `rows = []`

| policy | scenario | change_per_week_chf | change_pct | offpeak_occ_pts | share_repriced | Day_24w_chf | Weekend_24w_chf | Lunch_24w_chf | Evening_24w_chf |
|---|---|---|---|---|---|---|---|---|---|
| per_slot_3pct | low | 254.012 | 0.011 | 5.833 | 0.945 | 933.83 | -2353.07 | -404.79 | 7920.31 |
| per_slot_3pct | mid | 182.772 | 0.008 | 8.08 | 0.945 | 6264.86 | -4552.15 | -1549.81 | 4223.63 |
| per_slot_3pct | high | -7.379 | -0.0 | 10.436 | 0.945 | 13233.71 | -8317.17 | -3600.67 | -1492.96 |
| min_gain_10pct | low | 184.149 | 0.008 | 4.996 | 0.677 | 126.4 | -3533.44 | -305.64 | 8132.25 |
| min_gain_10pct | mid | 170.689 | 0.008 | 7.101 | 0.677 | 5629.41 | -3885.36 | -1764.9 | 4117.38 |
| min_gain_10pct | high | 118.197 | 0.005 | 9.303 | 0.677 | 11820.29 | -5892.81 | -3498.26 | 407.51 |
| protect_evening | low | 250.542 | 0.011 | 3.238 | 0.612 | -1002.22 | -3514.74 | -300.16 | 10830.12 |
| protect_evening | mid | 164.624 | 0.007 | 4.77 | 0.612 | 2884.86 | -3829.84 | -1685.9 | 6581.85 |
| protect_evening | high | 78.715 | 0.003 | 6.425 | 0.612 | 8157.03 | -5891.43 | -3576.78 | 3200.34 |
| protect_evening_weekend | low | 255.031 | 0.011 | 3.232 | 0.544 | -1029.22 | -3393.9 | -302.85 | 10846.71 |
| protect_evening_weekend | mid | 222.317 | 0.01 | 4.764 | 0.544 | 2854.65 | -2441.83 | -1688.59 | 6611.37 |
| protect_evening_weekend | high | 217.844 | 0.01 | 6.438 | 0.544 | 8210.82 | -2592.63 | -3579.47 | 3189.53 |
| evening_guard_3pct | low | 526.79 | 0.023 | 3.773 | 0.706 | -514.92 | 3026.82 | -76.71 | 10207.76 |
| evening_guard_3pct | mid | 225.454 | 0.01 | 5.318 | 0.706 | 2762.82 | -3376.16 | -953.51 | 6977.75 |
| evening_guard_3pct | high | -162.5 | -0.007 | 7.307 | 0.706 | 8789.07 | -11195.35 | -2843.52 | 1349.79 |
| evening_lunch_guard_5pct | low | 513.335 | 0.023 | 3.0 | 0.606 | -528.71 | 2792.7 | 140.0 | 9916.05 |
| evening_lunch_guard_5pct | mid | 212.642 | 0.009 | 4.172 | 0.606 | 1346.78 | -2939.39 | -16.25 | 6712.27 |
| evening_lunch_guard_5pct | high | -173.71 | -0.008 | 5.788 | 0.606 | 5640.7 | -9749.31 | -1630.45 | 1570.03 |
| robust_8pct | low | 248.195 | 0.011 | 3.399 | 0.632 | -759.23 | -3367.92 | -908.31 | 10992.14 |
| robust_8pct | mid | 200.308 | 0.009 | 4.899 | 0.632 | 2632.8 | -2443.7 | -2026.57 | 6644.85 |
| robust_8pct | high | 175.759 | 0.008 | 6.811 | 0.632 | 8487.3 | -2632.23 | -3712.89 | 2076.03 |
```text
                      policy scenario  change_per_week_chf  change_pct  offpeak_occ_pts  share_repriced  Day_24w_chf  Weekend_24w_chf  Lunch_24w_chf  Evening_24w_chf
0              per_slot_3pct      low              254.012       0.011            5.833           0.945       933.83         -2353.07        -404.79          7920.31
1              per_slot_3pct      mid              182.772       0.008            8.080           0.945      6264.86         -4552.15       -1549.81          4223.63
2              per_slot_3pct     high               -7.379      -0.000           10.436           0.945     13233.71         -8317.17       -3600.67         -1492.96
3             min_gain_10pct      low              184.149       0.008            4.996           0.677       126.40         -3533.44        -305.64          8132.25
4             min_gain_10pct      mid              170.689       0.008            7.101           0.677      5629.41         -3885.36       -1764.90          4117.38
5             min_gain_10pct     high              118.197       0.005            9.303           0.677     11820.29         -5892.81       -3498.26           407.51
6            protect_evening      low              250.542       0.011            3.238           0.612     -1002.22         -3514.74        -300.16         10830.12
7            protect_evening      mid              164.624       0.007            4.770           0.612      2884.86         -3829.84       -1685.90          6581.85
8            protect_evening     high               78.715       0.003            6.425           0.612      8157.03         -5891.43       -3576.78          3200.34
9    protect_evening_weekend      low              255.031       0.011            3.232           0.544     -1029.22         -3393.90        -302.85         10846.71
10   protect_evening_weekend      mid              222.317       0.010            4.764           0.544      2854.65         -2441.83       -1688.59          6611.37
11   protect_evening_weekend     high              217.844       0.010            6.438           0.544      8210.82         -2592.63       -3579.47          3189.53
12        evening_guard_3pct      low              526.790       0.023            3.773           0.706      -514.92          3026.82         -76.71         10207.76
13        evening_guard_3pct      mid              225.454       0.010            5.318           0.706      2762.82         -3376.16        -953.51          6977.75
14        evening_guard_3pct     high             -162.500      -0.007            7.307           0.706      8789.07        -11195.35       -2843.52          1349.79
15  evening_lunch_guard_5pct      low              513.335       0.023            3.000           0.606      -528.71          2792.70         140.00          9916.05
16  evening_lunch_guard_5pct      mid              212.642       0.009            4.172           0.606      1346.78         -2939.39         -16.25          6712.27
17  evening_lunch_guard_5pct     high             -173.710      -0.008            5.788           0.606      5640.70         -9749.31       -1630.45          1570.03
18               robust_8pct      low              248.195       0.011            3.399           0.632      -759.23         -3367.92        -908.31         10992.14
19               robust_8pct      mid              200.308       0.009            4.899           0.632      2632.80         -2443.70       -2026.57          6644.85
20               robust_8pct     high              175.759       0.008            6.811           0.632      8487.30         -2632.23       -3712.89          2076.03
```

## Demand curves for upcoming slots

### Cell 15: `slot_features = spark.sql(f"SELECT * FROM {GOLD}.slot_features WHERE is_future").toPandas()`

```text
Wrote `serverless_stable_yqq46w_catalog`.`b4l_gold`.`slot_demand_curves`: 6,644 rows
```
| demo_label | candidate_price_chf | is_tariff | is_recommended | pred_fill | expected_courts_booked | expected_revenue_chf |
|---|---|---|---|---|---|---|
| Quiet Tuesday lunch | 20.0 | False | False | 0.394 | 5.906 | 130.126 |
| Quiet Tuesday lunch | 21.0 | False | False | 0.394 | 5.906 | 135.033 |
| Quiet Tuesday lunch | 22.0 | False | False | 0.393 | 5.896 | 139.714 |
| Quiet Tuesday lunch | 23.0 | False | False | 0.392 | 5.882 | 144.277 |
| Quiet Tuesday lunch | 24.0 | False | False | 0.39 | 5.854 | 148.496 |
| Quiet Tuesday lunch | 25.0 | False | False | 0.385 | 5.774 | 151.356 |
| Quiet Tuesday lunch | 26.0 | False | False | 0.385 | 5.774 | 156.13 |
| Quiet Tuesday lunch | 27.0 | False | False | 0.385 | 5.774 | 160.904 |
| Quiet Tuesday lunch | 28.0 | False | True | 0.385 | 5.774 | 165.678 |
| Quiet Tuesday lunch | 29.0 | False | False | 0.359 | 5.381 | 159.062 |
| Quiet Tuesday lunch | 30.0 | False | False | 0.345 | 5.179 | 157.368 |
| Quiet Tuesday lunch | 31.0 | False | False | 0.345 | 5.178 | 161.525 |
| Quiet Tuesday lunch | 32.0 | True | False | 0.314 | 4.713 | 150.82 |
| Quiet Tuesday lunch | 33.0 | False | False | 0.307 | 4.598 | 150.742 |
| Quiet Tuesday lunch | 34.0 | False | False | 0.305 | 4.578 | 153.652 |
| Quiet Tuesday lunch | 35.0 | False | False | 0.299 | 4.492 | 154.222 |
| Quiet Tuesday lunch | 36.0 | False | False | 0.299 | 4.492 | 157.714 |
| Quiet Tuesday lunch | 37.0 | False | False | 0.291 | 4.36 | 156.311 |
| Quiet Tuesday lunch | 38.0 | False | False | 0.291 | 4.36 | 159.671 |
| Quiet Tuesday lunch | 39.0 | False | False | 0.291 | 4.36 | 163.031 |
| Quiet Tuesday lunch | 40.0 | False | False | 0.274 | 4.115 | 156.611 |
| Quiet Tuesday lunch | 41.0 | False | False | 0.274 | 4.115 | 159.726 |
| Quiet Tuesday lunch | 42.0 | False | False | 0.274 | 4.115 | 162.841 |
| Rainy Saturday spike | 18.0 | False | False | 0.633 | 10.135 | 224.431 |
| Rainy Saturday spike | 19.0 | False | False | 0.624 | 9.985 | 225.707 |

*16 more rows not shown.*
