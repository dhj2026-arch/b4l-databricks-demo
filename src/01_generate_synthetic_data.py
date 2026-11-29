# Databricks notebook source
# MAGIC %md
# MAGIC # 01 · Synthetic bronze data for the B4L Smart Badminton Center
# MAGIC
# MAGIC Simulates 24 weeks of history plus the next 14 days of bookings for the 16 courts at Malley (SPEC.md 4 and 4.1)
# MAGIC and plays the source systems: Deciplus, weather, calendar and the sponsorship CRM. Steps:
# MAGIC
# MAGIC 1. Create the bronze/silver/gold/models schemas, the `landing` volume and the HMAC pseudonymisation secret if missing.
# MAGIC 2. Run the deterministic simulator (`src/b4l`), validate it (hard rules, statistical checks, demo moments).
# MAGIC 3. Inject ~1% deliberate defects for the Lakeflow expectations.
# MAGIC 4. Drop each source export as raw JSON files in `/Volumes/{catalog}/{prefix}_bronze/landing/<table>/`, the way a
# MAGIC    scheduled Deciplus export would land. The Lakeflow pipeline (02) ingests them with Auto Loader into bronze
# MAGIC    streaming tables. Generator metadata (`run_info`, `demo_moments`, `data_quality_report`) stays as tables.
# MAGIC 5. Fail the task if any hard rule or demo moment failed (statistical checks only warn).

# COMMAND ----------

dbutils.widgets.text("catalog", "serverless_stable_yqq46w_catalog")
dbutils.widgets.text("schema_prefix", "b4l")
dbutils.widgets.text("seed", "20261123")
dbutils.widgets.text("secret_scope", "b4l")
dbutils.widgets.text("as_of_date", "")
dbutils.widgets.text("n_players", "3000")

CATALOG = dbutils.widgets.get("catalog").strip()
PREFIX = dbutils.widgets.get("schema_prefix").strip()
SEED = int(dbutils.widgets.get("seed").strip())
SECRET_SCOPE = dbutils.widgets.get("secret_scope").strip()
AS_OF_RAW = dbutils.widgets.get("as_of_date").strip()
N_PLAYERS = int(dbutils.widgets.get("n_players").strip())

# COMMAND ----------

import os
import re
import secrets
import sys
from datetime import date, datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.abspath("."))

from b4l import generator, schemas

for part in (CATALOG, PREFIX):
    if not re.fullmatch(r"[A-Za-z0-9_]+", part):
        raise ValueError(f"Invalid identifier: {part!r}")

AS_OF = date.fromisoformat(AS_OF_RAW) if AS_OF_RAW else datetime.now(ZoneInfo("Europe/Zurich")).date()
BRONZE = f"`{CATALOG}`.`{PREFIX}_bronze`"
# Timestamps are naive Lausanne wall-clock times; a UTC session stores them unshifted (the pipeline reads in UTC too).
spark.conf.set("spark.sql.session.timeZone", "UTC")
print(f"catalog={CATALOG} prefix={PREFIX} seed={SEED} as_of={AS_OF} players={N_PLAYERS}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Schemas and pseudonymisation secret

# COMMAND ----------

LAYER_COMMENTS = {
    "bronze": "B4L raw synthetic booking-system data (contains fictitious PII)",
    "silver": "B4L cleaned, deduplicated and pseudonymised data (Lakeflow pipeline)",
    "gold": "B4L analytics tables for Genie, the staff app and the sponsor portal",
    "models": "B4L ML features, models and batch predictions",
}
for layer, comment in LAYER_COMMENTS.items():
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS `{CATALOG}`.`{PREFIX}_{layer}` COMMENT '{comment}'")
spark.sql(f"CREATE VOLUME IF NOT EXISTS `{CATALOG}`.`{PREFIX}_bronze`.`{schemas.LANDING_VOLUME}` "
          "COMMENT 'Landing zone: raw source-system exports, ingested by Auto Loader in the Lakeflow pipeline'")

from databricks.sdk import WorkspaceClient

w = WorkspaceClient()
if SECRET_SCOPE not in {s.name for s in w.secrets.list_scopes()}:
    w.secrets.create_scope(scope=SECRET_SCOPE)
    print(f"Created secret scope '{SECRET_SCOPE}'")
if "pseudonymisation_key" not in {k.key for k in w.secrets.list_secrets(scope=SECRET_SCOPE)}:
    w.secrets.put_secret(scope=SECRET_SCOPE, key="pseudonymisation_key", string_value=secrets.token_hex(32))
    print(f"Created secret {SECRET_SCOPE}/pseudonymisation_key (random, never printed)")
else:
    print(f"Secret {SECRET_SCOPE}/pseudonymisation_key exists; keeping it so player_uuid values stay stable")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Simulate and validate

# COMMAND ----------

bronze, world, res = generator.generate(SEED, AS_OF, n_players=N_PLAYERS)
report = bronze["data_quality_report"]
bronze = generator.inject_dirty_rows(bronze, SEED)

print(f"Window {world.window_start} .. {world.window_end}")
for name in schemas.BRONZE:
    print(f"  {name:<22} {len(bronze[name]):>8,} rows")
display(report)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Land the source exports, write the generator metadata

# COMMAND ----------

table_types = {r.table_name: r.table_type for r in spark.sql(
    f"SELECT table_name, table_type FROM `{CATALOG}`.information_schema.tables WHERE table_schema = '{PREFIX}_bronze'"
).collect()}

for name, columns in schemas.BRONZE.items():
    fq = f"{BRONZE}.`{name}`"
    pdf = generator.to_schema(name, bronze[name])
    sdf = spark.createDataFrame(pdf, schema=schemas.struct_ddl(columns))
    if name in schemas.LANDED_TABLES:
        # The pipeline owns this name as a streaming table; a plain table left by an older run would block it.
        if table_types.get(name) not in (None, "STREAMING_TABLE"):
            spark.sql(f"DROP TABLE {fq}")
        path = schemas.landing_path(CATALOG, PREFIX, name)
        (sdf.coalesce(1).write.mode("overwrite").option("timestampFormat", schemas.LANDING_TIMESTAMP_FORMAT)
         .format(schemas.LANDING_FORMAT).save(path))
        print(f"Landed {path}: {len(pdf):,} rows")
        continue
    comment = schemas.BRONZE_COMMENTS.get(name, "").replace("'", "\\'")
    spark.sql(f"CREATE OR REPLACE TABLE {fq} ({schemas.ddl(columns)}) COMMENT '{comment}'")
    sdf.write.mode("append").saveAsTable(f"{CATALOG}.{PREFIX}_bronze.{name}")
    print(f"Wrote {fq}: {len(pdf):,} rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Gate on data quality

# COMMAND ----------

failed = report[~report["passed"]]
warn = failed[failed["category"] != "hard_rule"]
hard = failed[failed["category"] == "hard_rule"]
for r in warn.itertuples():
    print(f"WARN {r.check_name}: observed {r.observed}, expected {r.expected}")
if len(hard):
    details = "\n".join(f"  {r.check_name}: observed {r.observed}, expected {r.expected}" for r in hard.itertuples())
    raise RuntimeError(f"{len(hard)} hard rule(s) failed; try another seed or as_of_date:\n{details}")

run_id = bronze["run_info"]["run_id"].iloc[0]
print(f"All hard rules and demo moments passed ({len(report)} checks, {len(warn)} warnings). run_id={run_id}")
dbutils.jobs.taskValues.set(key="run_id", value=run_id)
dbutils.jobs.taskValues.set(key="as_of_date", value=AS_OF.isoformat())
