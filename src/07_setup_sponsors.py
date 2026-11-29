# Databricks notebook source
# MAGIC %md
# MAGIC # 07 · Sponsor reporting tables and access
# MAGIC
# MAGIC Builds the gold tables behind the Sponsor Portal (**My sponsorship**) and the staff app **Sponsors** tab,
# MAGIC and restricts them with a Unity Catalog **row filter**: each signed-in user sees only the sponsor they are
# MAGIC mapped to in `gold.sponsor_access`.
# MAGIC
# MAGIC | Table | One row per | Filtered |
# MAGIC |---|---|---|
# MAGIC | `sponsor_contracts` | contract: package, asset, dates, price, promised impressions, renewal flag | yes |
# MAGIC | `sponsor_delivery_monthly` | contract × month: impressions delivered vs promised, cumulative pacing | yes |
# MAGIC | `sponsor_engagement_monthly` | contract × month × activation: QR scans, promo codes, league matches, event days | yes |
# MAGIC | `sponsor_access` | principal → sponsor (`*` = all sponsors) | not readable by sponsors |
# MAGIC
# MAGIC Impressions are counted from completed bookings with the assumptions in `src/b4l/sponsorship.py`. Cells
# MAGIC with fewer than 10 people are suppressed (k-anonymity). The Sponsor Portal's own service principal only gets
# MAGIC `SELECT` on `gold.sponsor_metrics` (the media kit); sponsor reporting is read with the signed-in user's token.

# COMMAND ----------

dbutils.widgets.text("catalog", "serverless_stable_yqq46w_catalog")
dbutils.widgets.text("schema_prefix", "b4l")
dbutils.widgets.text("staff_app_name", "b4l-staff-ops")
dbutils.widgets.text("sponsor_app_name", "b4l-sponsor-portal")
dbutils.widgets.text("demo_sponsor_user", "")
dbutils.widgets.text("demo_sponsor_id", "SP001")

CATALOG = dbutils.widgets.get("catalog").strip()
SCHEMA_PREFIX = dbutils.widgets.get("schema_prefix").strip()
STAFF_APP_NAME = dbutils.widgets.get("staff_app_name").strip()
SPONSOR_APP_NAME = dbutils.widgets.get("sponsor_app_name").strip()
DEMO_USER = dbutils.widgets.get("demo_sponsor_user").strip() or spark.sql("SELECT current_user()").first()[0]
DEMO_SPONSOR = dbutils.widgets.get("demo_sponsor_id").strip()

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.abspath("."))

from databricks.sdk import WorkspaceClient

from b4l import schemas
from b4l import sponsorship as sp

spark.conf.set("spark.sql.session.timeZone", "UTC")
w = WorkspaceClient()
BRONZE = f"`{CATALOG}`.`{SCHEMA_PREFIX}_bronze`"
SILVER = f"`{CATALOG}`.`{SCHEMA_PREFIX}_silver`"
GOLD = f"`{CATALOG}`.`{SCHEMA_PREFIX}_gold`"
if DEMO_SPONSOR not in {s[0] for s in sp.SPONSORS}:
    raise ValueError(f"Unknown demo_sponsor_id {DEMO_SPONSOR!r}")


def app_principal(name: str) -> str | None:
    try:
        app = w.apps.get(name)
        print(f"App '{name}' service principal: {app.service_principal_name} ({app.service_principal_client_id})")
        return app.service_principal_client_id
    except Exception as e:  # noqa: BLE001
        print(f"WARN app '{name}' not found ({e}); skipping its grants and checks")
        return None


STAFF_SP = app_principal(STAFF_APP_NAME)
SPONSOR_SP = app_principal(SPONSOR_APP_NAME)
print(f"demo sponsor user={DEMO_USER} -> {DEMO_SPONSOR}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Compute the gold tables (from silver)

# COMMAND ----------

as_of, window_start = spark.sql(f"SELECT as_of_date, window_start FROM {BRONZE}.run_info").first()
bookings = spark.sql(f"SELECT booking_id, court_id, start_ts, status FROM {SILVER}.bookings").toPandas()
participants = spark.sql(f"SELECT booking_id, player_uuid FROM {SILVER}.booking_participants").toPandas()
check_ins = spark.sql(f"SELECT booking_id, persons FROM {SILVER}.check_ins").toPandas()
calendar = spark.sql(f"SELECT date, day_type FROM {SILVER}.calendar").toPandas()
sponsors = spark.table(f"{SILVER}.sponsors").toPandas()
contracts = spark.table(f"{SILVER}.sponsor_contracts").toPandas()
activations = spark.table(f"{SILVER}.sponsor_activations").toPandas().rename(columns={"player_uuid": "player_key"})

v = sp.visits(bookings, participants, check_ins, calendar, "player_uuid")
gold = {"sponsor_contracts": sp.gold_contracts(sponsors, contracts, as_of)}
gold["sponsor_delivery_monthly"] = sp.delivery_monthly(gold["sponsor_contracts"], v, as_of, window_start)
gold["sponsor_engagement_monthly"] = sp.engagement_monthly(gold["sponsor_contracts"], activations)
gold["sponsor_access"] = sp.access_rows(DEMO_USER, DEMO_SPONSOR, STAFF_SP)
print(f"as_of={as_of} window_start={window_start} visits={len(v):,}")
for name, pdf in gold.items():
    print(f"{name}: {len(pdf):,} rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Write the tables, the access rule and the row filter

# COMMAND ----------

TABLE_COMMENTS = {
    "sponsor_contracts": "Sponsorship contracts with status and renewal flag (row filter: own sponsor only)",
    "sponsor_delivery_monthly": "Impressions delivered vs promised per contract and month (row filter: own sponsor only)",
    "sponsor_engagement_monthly": "Sponsor activations per contract, month and type, k>=10 (row filter: own sponsor only)",
    "sponsor_access": "Who may see which sponsor: principal -> sponsor_id ('*' = all). Drives the row filter",
}


def table_exists(name: str) -> bool:
    return spark.catalog.tableExists(f"{CATALOG}.{SCHEMA_PREFIX}_gold.{name}")


def write(name: str) -> None:
    columns = schemas.SPONSOR_GOLD[name]
    fq = f"{GOLD}.`{name}`"
    if name in sp.FILTERED_TABLES and table_exists(name):
        spark.sql(f"ALTER TABLE {fq} DROP ROW FILTER")
    comment = TABLE_COMMENTS[name].replace("'", "\\'")
    spark.sql(f"CREATE OR REPLACE TABLE {fq} ({schemas.ddl(columns)}) COMMENT '{comment}'")
    pdf = gold[name][schemas.column_names(columns)]
    sdf = spark.createDataFrame(pdf.astype(object).where(pdf.notna(), None),
                                schema=", ".join(f"{c} {t}" for c, t, _ in columns))
    sdf.write.mode("append").saveAsTable(f"{CATALOG}.{SCHEMA_PREFIX}_gold.{name}")
    print(f"Wrote {fq}: {len(pdf):,} rows")


write("sponsor_access")
spark.sql(sp.visible_fn_sql(CATALOG, SCHEMA_PREFIX))
spark.sql(sp.row_filter_fn_sql(CATALOG, SCHEMA_PREFIX))
for name in sp.FILTERED_TABLES:
    write(name)
    spark.sql(f"ALTER TABLE {GOLD}.`{name}` SET ROW FILTER {GOLD}.sponsor_row_filter ON (sponsor_id)")
    print(f"OK   row filter on {name}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Grants
# MAGIC
# MAGIC The staff app already has `SELECT` on the gold schema (from `06_setup_genie`); the row filter maps it to all
# MAGIC sponsors. The Sponsor Portal's service principal gets the media kit only.

# COMMAND ----------

if SPONSOR_SP:
    for stmt in [
        f"GRANT USE CATALOG ON CATALOG `{CATALOG}` TO `{SPONSOR_SP}`",
        f"GRANT USE SCHEMA ON SCHEMA {GOLD} TO `{SPONSOR_SP}`",
        f"GRANT SELECT ON TABLE {GOLD}.sponsor_metrics TO `{SPONSOR_SP}`",
    ]:
        spark.sql(stmt)
        print(f"OK   {stmt}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Checks

# COMMAND ----------

failures = []


def check(ok: bool, label: str) -> None:
    print(f"{'OK  ' if ok else 'FAIL'} {label}")
    if not ok:
        failures.append(label)


me = spark.sql("SELECT current_user()").first()[0]
for name in sp.FILTERED_TABLES:
    seen = {r[0] for r in spark.sql(f"SELECT DISTINCT sponsor_id FROM {GOLD}.`{name}`").collect()}
    if me == DEMO_USER:
        check(seen == {DEMO_SPONSOR}, f"{me} reads only {DEMO_SPONSOR} in {name} (saw {sorted(seen)})")
    else:
        check(not seen, f"{me} (unmapped) reads no rows in {name} (saw {sorted(seen)})")

all_ids = [s[0] for s in sp.SPONSORS]


def visible(principal: str) -> list[str]:
    return [sid for sid in all_ids
            if spark.sql(f"SELECT {GOLD}.sponsor_visible_to(:p, :s)", args={"p": principal, "s": sid}).first()[0]]


check(visible(DEMO_USER) == [DEMO_SPONSOR], f"demo user {DEMO_USER} -> {DEMO_SPONSOR} only")
if STAFF_SP:
    check(visible(STAFF_SP) == all_ids, f"staff app {STAFF_SP} -> all sponsors")
check(visible("someone.else@example.com") == [], "an unmapped user -> no sponsor")
if SPONSOR_SP:
    check(visible(SPONSOR_SP) == [], f"sponsor portal app {SPONSOR_SP} -> no sponsor reporting rows")
    grants = spark.sql(f"SHOW GRANTS `{SPONSOR_SP}` ON SCHEMA {GOLD}").toPandas()
    on_schema = set(grants.loc[grants["ObjectType"] == "SCHEMA", "ActionType"])
    check(on_schema == {"USE SCHEMA"}, f"sponsor portal on the gold schema: {sorted(on_schema)}")
    for table, expected in [("sponsor_metrics", {"SELECT"}), ("player_features", set())]:
        g = spark.sql(f"SHOW GRANTS `{SPONSOR_SP}` ON TABLE {GOLD}.{table}").toPandas()
        direct = set(g.loc[g["ObjectType"] == "TABLE", "ActionType"])
        check(direct == expected, f"sponsor portal on {table}: {sorted(direct) or 'no access'}")

display(spark.sql(f"""
  SELECT c.sponsor_name, c.package_label, c.asset, d.month, d.impressions_delivered, d.impressions_promised,
         round(d.delivery_pct, 2) AS delivery_pct
  FROM {GOLD}.sponsor_delivery_monthly d JOIN {GOLD}.sponsor_contracts c USING (contract_id)
  ORDER BY d.month"""))
if failures:
    raise RuntimeError(f"{len(failures)} check(s) failed: {failures}")
