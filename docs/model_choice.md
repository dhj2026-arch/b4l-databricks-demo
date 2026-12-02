# Why LightGBM

The demo trains three LightGBM models in `src/03_train_mlflow_models.py`: fill probability, player churn and late-cancellation risk. LightGBM was chosen because the data is tabular, it can guarantee that a higher price never predicts more bookings, and it is fast and cheap to run in a daily job. No other algorithms were compared in the build; the only benchmark is the simple "last 4 weeks' fill" rule.

## Why it fits this problem

**1. Tabular data with interactions.** Each row is a slot or a player with mixed features: day, hour, tier, holidays, rain, temperature, Aréna events, recent fill and price. Effects combine (rain matters on Saturday mornings, hardly at all on a full Tuesday evening). Gradient-boosted trees learn these combinations without hand-written rules, and for tables of this size (5,000 to 33,000 rows) they are usually the strongest and simplest choice.

**2. A higher price never predicts more bookings.** This is the deciding reason for the fill model. LightGBM enforces it per feature (`ml_features.FILL_MONOTONE`, `monotone_constraints_method="advanced"`), and the training notebook stops if the learned price curve ever goes the wrong way. Without it, the model could learn noise such as "slots at CHF 38 filled better" and recommend raising prices to fill courts.

**3. Predictions stay between 0 and 1.** The fill model predicts the share of courts booked. With the `cross_entropy` objective its output is always a valid share, so expected revenue (price × predicted fill × courts) stays sensible.

**4. Little data preparation.** Day of week and tier are used directly as categories, missing values (for example a slot with no 4-week history) are handled natively, and no feature scaling is needed.

**5. Cheap to run and easy to deploy.** All three models train in about 1.5 minutes inside the daily job on serverless compute. The scikit-learn interface lets MLflow log and register them in Unity Catalog with the `champion` alias, and batch scoring is a plain pandas `predict`.

**6. One algorithm for all three models.** Same library, settings style and validation pattern, so there is less for B4L to maintain.

## How well it does

Reference run 25222578340324, validated on the last 4 weeks (see `evidence/run_25222578340324/notebooks/train_models.md`):

| Model | Result | Compared with |
|---|---|---|
| Fill | average error 0.087 | 0.115 with the last 4 weeks' fill: about 24% better |
| Churn | AUC 0.79; 49% of the top 10% actually drift away | 11% base rate: about 4.4 times better than random |
| Late cancellation | AUC 0.63; 13% of the top 10% cancel late | 6.6% base rate: about 2 times better |

The cancellation model is the weakest, so it only triggers a gentle action ("confirm with the booker 24 h before, line up the waitlist") and never a penalty for the player.

The learned price response is sensible: predicted fill on Day slots falls from 0.32 at 70% of the tariff to 0.13 at 130%, while evenings barely react (0.52 to 0.43). Evening revenue therefore rises with price until the CHF 42 ceiling, which is why evening prices go up a little and why passes and the guardrails matter.

## Trade-offs and alternatives

- **Logistic or linear model with log price.** Easier to explain, and gives one price-sensitivity number per segment directly. A good benchmark, and possibly the better choice with the small amount of data from a real pilot. Not tested here.
- **XGBoost or CatBoost.** Would perform about the same. LightGBM was picked for speed and built-in monotone constraints.
- **Deep learning.** Overkill for about 30,000 rows and harder to explain.
- **Correlation versus cause and effect.** A tree model learns patterns, not causes. The price effect is genuine here only because prices were randomised in the simulated price tests. Real B4L history has the same problem (prices never varied), which is why the pilot needs a randomised price test. The algorithm alone can't fix that.
- **Explaining single predictions.** LightGBM can break a prediction down into feature contributions (SHAP-style values). The app doesn't show this yet; today it shows the demand curve behind each price.

## Short answer

"It's the standard choice for tabular data like bookings, it lets us guarantee a higher price never predicts more bookings, and it's cheap to run every day. In the pilot we'll also compare it with a simpler model once we have real price-test data."
