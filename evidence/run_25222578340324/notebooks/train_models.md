# train_models

Notebook `03_train_mlflow_models` · task run `248995746905607` · SUCCESS · 2026-11-29T19:00:56+00:00 to 2026-11-29T19:02:35+00:00

Outputs exported from the job run. The code is in the repo; each heading quotes the cell's first line.

# 03 · Train the B4L models (fill probability, churn, cancellation risk)

Trains three LightGBM models, logs them to MLflow and registers them in Unity Catalog under `{prefix}_models`
with the alias `champion` (SPEC.md 5.B):

| Model | Predicts | Training data |
|---|---|---|
| `fill_probability_model` | share of available courts booked for a slot, given its price | simulated price-test replays of the 24 weeks of history |
| `player_churn_model` | a regular drops below 35% of their usual monthly plays in the next 30 days | silver bookings, weekly snapshots |
| `cancellation_risk_model` | a booking ends as a late cancellation or no-show | silver bookings |

**Why price-test replays?** The real history was sold at the published tariff, so price never varies and a model
can't learn how demand reacts to it. The notebook re-runs the same simulator as notebook 01 (same seed, same
players) with a random price inside the guardrails for every hour, like an A/B price test. The fill model is
constrained so a higher price never predicts a higher fill. Each model is validated on the last 4 weeks of
history, then refitted on all of it before registration.

### Cell 2: `%pip install -q lightgbm==4.5.0 "mlflow-skinny[databricks]>=2.16,<4"`

```text
[43mNote: you may need to restart the kernel using %restart_python or dbutils.library.restartPython() to use updated packages.[0m
```

### Cell 5: `import os`

```text
{"ts": "2026-11-29 19:01:26.860", "level": "WARNING", "logger": "pyspark.sql.connect.logging", "msg": "Effective usage policy for this session is cct.Cihqb2JzLzI5Mzk0MDU4MTEwNzUwMi9ydW5zLzI1MjIyNTc4MzQwMzI0EAEgATIkMDFhMjI4YWUtODliOC03ZDg2LWE4ZWQtODE2NWY4MzM0ZDQ2OiRjMmZiYWUzYS02MzYyLTM5ZTItYmNkMS0zNjU4MTNjOTliNDBKDAjo7LHYBhCAnLenA1ACWAFgAWi048qdgMWjDYgBAA==.", "context": {}}
{"ts": "2026-11-29 19:01:26.860", "level": "WARNING", "logger": "pyspark.sql.connect.logging", "msg": "Effective usage policy for this session is cct.Cihqb2JzLzI5Mzk0MDU4MTEwNzUwMi9ydW5zLzI1MjIyNTc4MzQwMzI0EAEgATIkMDFhMjI4YWUtODliOC03ZDg2LWE4ZWQtODE2NWY4MzM0ZDQ2OiRjMmZiYWUzYS02MzYyLTM5ZTItYmNkMS0zNjU4MTNjOTliNDBKDAjo7LHYBhCAnLenA1ACWAFgAWi048qdgMWjDYgBAA==.", "context": {}}
{"ts": "2026-11-29 19:01:26.860", "level": "WARNING", "logger": "pyspark.sql.connect.logging", "msg": "Effective usage policy for this session is cct.Cihqb2JzLzI5Mzk0MDU4MTEwNzUwMi9ydW5zLzI1MjIyNTc4MzQwMzI0EAEgATIkMDFhMjI4YWUtODliOC03ZDg2LWE4ZWQtODE2NWY4MzM0ZDQ2OiRjMmZiYWUzYS02MzYyLTM5ZTItYmNkMS0zNjU4MTNjOTliNDBKDAjo7LHYBhCAnLenA1ACWAFgAWi048qdgMWjDYgBAA==.", "context": {}}
```
```text
seed=20261123 as_of=2026-11-23 window_start=2026-06-08 validation from 2026-10-26
```

## Rebuild the simulator world and check it matches bronze

### Cell 7: `world = synth.build_world(SEED, AS_OF, N_PLAYERS)`

```text
Rebuilt world matches bronze: 19,876 bookings
```

## Fill probability model (price-test replays)

### Cell 9: `replays = []`

```text
replay 0: 19,745 bookings, revenue CHF 521,733
replay 1: 19,675 bookings, revenue CHF 519,860
replay 2: 19,665 bookings, revenue CHF 516,921
replay 3: 19,785 bookings, revenue CHF 523,407
[    27s] Wrote `serverless_stable_yqq46w_catalog`.`b4l_models`.`fill_training_slots`: 32,760 rows
{'val_mae': 0.08715441928373192, 'val_mae_baseline_hist4w': 0.11514776722424748, 'val_mean_pred': 0.32738157940600554, 'val_mean_actual': 0.3280021985202906, 'train_rows': 27288, 'val_rows': 5472}
```

**Price response learned by the model** (validation slots, average predicted fill and expected revenue per slot
at each multiple of the published tariff, guardrails applied). Fill must fall as the price rises.

### Cell 11: `curve = []`

| Day | Evening | Lunch | Weekend |
|---|---|---|---|
| 0.321 | 0.52 | 0.411 | 0.453 |
| 0.284 | 0.503 | 0.382 | 0.423 |
| 0.258 | 0.493 | 0.37 | 0.405 |
| 0.206 | 0.465 | 0.331 | 0.365 |
| 0.182 | 0.442 | 0.311 | 0.343 |
| 0.15 | 0.427 | 0.289 | 0.318 |
| 0.133 | 0.427 | 0.269 | 0.301 |
| Day | Evening | Lunch | Weekend |
|---|---|---|---|
| 89.4 | 191.1 | 144.5 | 130.4 |
| 88.1 | 211.4 | 153.7 | 135.2 |
| 90.2 | 232.7 | 167.3 | 145.7 |
| 79.8 | 244.3 | 166.4 | 145.9 |
| 77.7 | 255.4 | 172.2 | 150.8 |
| 69.7 | 268.9 | 174.5 | 152.4 |
| 67.2 | 268.9 | 175.9 | 156.4 |

### Cell 12: `fill_final = fit_fill(fill)`

```text
/databricks/python/lib/python3.12/site-packages/mlflow/types/utils.py:440: UserWarning: Hint: Inferred schema contains integer column(s). Integer columns in Python cannot represent missing values. If your input data contains missing values at inference time, it will be encoded as floats and will cause a schema enforcement error. The best way to avoid this problem is to infer the model schema based on a realistic data sample (training dataset) that includes missing values. Alternatively, you can declare integer columns as doubles (float64) whenever these columns may have missing values. See `Handling Integers With Missing Values <https://www.mlflow.org/docs/latest/models.html#handling-integers-with-missing-values>`_ for more details.
  warnings.warn(
2026/11/29 19:02:05 WARNING mlflow.models.model: `artifact_path` is deprecated. Please use `name` instead.
🔗 View Logged Model at: https://<workspace-host>/ml/experiments/3560112295221458/models/m-e43fa2bf381d4aee8f89fbe3be926d19?o=<workspace-id>
Registered model 'serverless_stable_yqq46w_catalog.b4l_models.fill_probability_model' already exists. Creating a new version of this model...
```
*Rich output (chart or HTML) not captured as text.*
```text
🔗 Created version '7' of model 'serverless_stable_yqq46w_catalog.b4l_models.fill_probability_model': https://<workspace-host>/explore/data/models/serverless_stable_yqq46w_catalog/b4l_models/fill_probability_model/version/7?o=<workspace-id>
```
```text
[    43s] Registered serverless_stable_yqq46w_catalog.b4l_models.fill_probability_model v7 (alias champion): {'val_mae': 0.08715441928373192, 'val_mae_baseline_hist4w': 0.11514776722424748, 'val_mean_pred': 0.32738157940600554, 'val_mean_actual': 0.3280021985202906, 'train_rows': 27288, 'val_rows': 5472, 'pred_fill_x0.8_Day': 0.28392311024251743, 'pred_fill_x0.8_Evening': 0.5033710188075171, 'pred_fill_x0.8_Lunch': 0.3824576852103877, 'pred_fill_x0.8_Weekend': 0.42293455121809836, 'pred_fill_x1.2_Day': 0.14964732052571886, 'pred_fill_x1.2_Evening': 0.4269331579415151, 'pred_fill_x1.2_Lunch': 0.2889593548248403, 'pred_fill_x1.2_Weekend': 0.3177885299302584}
```

## Silver inputs for churn and cancellation

### Cell 14: `bookings = spark.sql(f"""`

```text
[    45s] bookings 19,876  completed participations 55,084  players 3,000
```

## Churn model (weekly snapshots of regulars)

### Cell 16: `dates = mf.churn_snapshot_dates(AS_OF, WINDOW_START)`

```text
[    47s] churn snapshots built for [datetime.date(2026, 10, 10), datetime.date(2026, 10, 17), datetime.date(2026, 10, 24)]
[    50s] Wrote `serverless_stable_yqq46w_catalog`.`b4l_models`.`churn_training_snapshots`: 5,244 rows
               size      mean
snapshot_date                
2026-10-10     1725  0.113623
2026-10-17     1747  0.108758
2026-10-24     1772  0.110609
{'val_auc': 0.7870642546358645, 'val_avg_precision': 0.4511820490142289, 'val_base_rate': 0.11060948081264109, 'val_top_decile_rate': 0.4858757062146893, 'train_rows': 3472, 'val_rows': 1772}
```
```text
/databricks/python/lib/python3.12/site-packages/mlflow/types/utils.py:440: UserWarning: Hint: Inferred schema contains integer column(s). Integer columns in Python cannot represent missing values. If your input data contains missing values at inference time, it will be encoded as floats and will cause a schema enforcement error. The best way to avoid this problem is to infer the model schema based on a realistic data sample (training dataset) that includes missing values. Alternatively, you can declare integer columns as doubles (float64) whenever these columns may have missing values. See `Handling Integers With Missing Values <https://www.mlflow.org/docs/latest/models.html#handling-integers-with-missing-values>`_ for more details.
  warnings.warn(
2026/11/29 19:02:20 WARNING mlflow.models.model: `artifact_path` is deprecated. Please use `name` instead.
🔗 View Logged Model at: https://<workspace-host>/ml/experiments/3560112295221458/models/m-278599acdbce4521a677328d85fed469?o=<workspace-id>
Registered model 'serverless_stable_yqq46w_catalog.b4l_models.player_churn_model' already exists. Creating a new version of this model...
```
*Rich output (chart or HTML) not captured as text.*
```text
🔗 Created version '7' of model 'serverless_stable_yqq46w_catalog.b4l_models.player_churn_model': https://<workspace-host>/explore/data/models/serverless_stable_yqq46w_catalog/b4l_models/player_churn_model/version/7?o=<workspace-id>
```
```text
[    55s] Registered serverless_stable_yqq46w_catalog.b4l_models.player_churn_model v7 (alias champion): {'val_auc': 0.7870642546358645, 'val_avg_precision': 0.4511820490142289, 'val_base_rate': 0.11060948081264109, 'val_top_decile_rate': 0.4858757062146893, 'train_rows': 3472, 'val_rows': 1772}
```

## Cancellation risk model (late cancellation or no-show)

### Cell 18: `cancel = mf.cancel_rows(bookings, players, weather)`

```text
[    56s] cancellation rows built
[    58s] Wrote `serverless_stable_yqq46w_catalog`.`b4l_models`.`cancellation_training_bookings`: 18,490 rows
{'val_auc': 0.6311894971720247, 'val_avg_precision': 0.1148359876706817, 'val_base_rate': 0.06611804767309876, 'val_top_decile_rate': 0.1278409090909091, 'train_rows': 14966, 'val_rows': 3524}
```
```text
/databricks/python/lib/python3.12/site-packages/mlflow/types/utils.py:440: UserWarning: Hint: Inferred schema contains integer column(s). Integer columns in Python cannot represent missing values. If your input data contains missing values at inference time, it will be encoded as floats and will cause a schema enforcement error. The best way to avoid this problem is to infer the model schema based on a realistic data sample (training dataset) that includes missing values. Alternatively, you can declare integer columns as doubles (float64) whenever these columns may have missing values. See `Handling Integers With Missing Values <https://www.mlflow.org/docs/latest/models.html#handling-integers-with-missing-values>`_ for more details.
  warnings.warn(
2026/11/29 19:02:28 WARNING mlflow.models.model: `artifact_path` is deprecated. Please use `name` instead.
🔗 View Logged Model at: https://<workspace-host>/ml/experiments/3560112295221458/models/m-fae81e41daa04cc0933fb61ed2337e64?o=<workspace-id>
Registered model 'serverless_stable_yqq46w_catalog.b4l_models.cancellation_risk_model' already exists. Creating a new version of this model...
```
*Rich output (chart or HTML) not captured as text.*
```text
🔗 Created version '7' of model 'serverless_stable_yqq46w_catalog.b4l_models.cancellation_risk_model': https://<workspace-host>/explore/data/models/serverless_stable_yqq46w_catalog/b4l_models/cancellation_risk_model/version/7?o=<workspace-id>
```
```text
[    63s] Registered serverless_stable_yqq46w_catalog.b4l_models.cancellation_risk_model v7 (alias champion): {'val_auc': 0.6311894971720247, 'val_avg_precision': 0.1148359876706817, 'val_base_rate': 0.06611804767309876, 'val_top_decile_rate': 0.1278409090909091, 'train_rows': 14966, 'val_rows': 3524}
```

### Cell 19: `summary = pd.DataFrame([`

| model | version | metric | value |
|---|---|---|---|
| fill_probability_model | 7 | val MAE (vs 4-week history) | 0.087 (baseline 0.115) |
| player_churn_model | 7 | val AUC / top-decile churn rate | 0.787 / 48.6% (base 11.1%) |
| cancellation_risk_model | 7 | val AUC / top-decile late rate | 0.631 / 12.8% (base 6.6%) |
