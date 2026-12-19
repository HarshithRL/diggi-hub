# Databricks notebook source
# MAGIC %md
# MAGIC # 11 Case review (human in the loop)
# MAGIC Interactive notebook to inspect one customer: profile, evidence, AI recommendation.
# MAGIC Writes approve / edit / reject decisions to `harshith_r.ai_module.case_review`.
# MAGIC
# MAGIC Set `CUSTOMER_ID` below (or leave blank to take the top High-risk worklist row).

# COMMAND ----------

from datetime import datetime
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    TimestampType,
)

CATALOG = "harshith_r"
AI = "ai_module"
CUSTOMER_ID = ""  # e.g. "1002083" — blank = top High by revenue_at_risk
DECISION = "approve"  # approve | edit | reject
REVIEWER_NOTE = ""  # optional free text; required when decision = edit
REVIEWER = "demo_reviewer"


def tbl(schema, name):
    return f"{CATALOG}.{schema}.{name}"


spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{AI}")

# Ensure review table exists
spark.sql(f"""
CREATE TABLE IF NOT EXISTS {tbl(AI, 'case_review')} (
  customer_id STRING,
  as_of_date DATE,
  decision STRING,
  reviewer_note STRING,
  reviewer STRING,
  recommendation_snapshot STRING,
  reviewed_at TIMESTAMP
) USING DELTA
""")

# COMMAND ----------

# MAGIC %md ## Resolve case

# COMMAND ----------

if CUSTOMER_ID:
    profile = spark.table(tbl("gold", "mart_case_profile")).where(F.col("customer_id") == CUSTOMER_ID)
else:
    profile = (
        spark.table(tbl("gold", "mart_case_profile"))
        .where("risk_band = 'High'")
        .orderBy(F.desc("revenue_at_risk_eur"))
        .limit(1)
    )

prof_rows = profile.collect()
assert prof_rows, "No case profile found — run 06_dashboard_marts first"
case = prof_rows[0]
CUSTOMER_ID = case["customer_id"]
AS_OF = case["as_of_date"]
print(f"Reviewing customer_id={CUSTOMER_ID} as_of={AS_OF}")
display(profile)

# COMMAND ----------

# MAGIC %md ## Evidence + recommendation

# COMMAND ----------

evidence = (
    spark.table(tbl(AI, "case_evidence"))
    .where((F.col("customer_id") == CUSTOMER_ID) & (F.col("as_of_date") == AS_OF))
    .orderBy("evidence_id")
)
display(evidence)

drivers = (
    spark.table(tbl("gold", "mart_case_drivers"))
    .where((F.col("customer_id") == CUSTOMER_ID) & (F.col("as_of_date") == AS_OF))
    .orderBy("rank")
)
display(drivers)

try:
    rec = (
        spark.table(tbl(AI, "case_recommendation"))
        .where((F.col("customer_id") == CUSTOMER_ID) & (F.col("as_of_date") == AS_OF))
    )
    display(rec)
    rec_text = rec.select("recommendation_text").first()
    rec_snap = rec_text[0] if rec_text else None
except Exception as e:
    print(f"No recommendation yet: {e}")
    rec_snap = None

# COMMAND ----------

# MAGIC %md ## Write decision
# MAGIC Valid decisions: `approve`, `edit`, `reject`. For `edit`, fill `REVIEWER_NOTE`.

# COMMAND ----------

assert DECISION in ("approve", "edit", "reject"), f"Invalid DECISION={DECISION}"
if DECISION == "edit":
    assert REVIEWER_NOTE.strip(), "REVIEWER_NOTE required when decision=edit"

decision_row = spark.createDataFrame(
    [
        (
            CUSTOMER_ID,
            str(AS_OF),
            DECISION,
            REVIEWER_NOTE or None,
            REVIEWER,
            rec_snap,
            datetime.utcnow().isoformat(timespec="seconds"),
        )
    ],
    schema=StructType(
        [
            StructField("customer_id", StringType()),
            StructField("as_of_date", StringType()),
            StructField("decision", StringType()),
            StructField("reviewer_note", StringType()),
            StructField("reviewer", StringType()),
            StructField("recommendation_snapshot", StringType()),
            StructField("reviewed_at", StringType()),
        ]
    ),
).withColumn("as_of_date", F.to_date("as_of_date")).withColumn(
    "reviewed_at", F.to_timestamp("reviewed_at")
)

decision_row.write.mode("append").saveAsTable(tbl(AI, "case_review"))
display(spark.table(tbl(AI, "case_review")).where(F.col("customer_id") == CUSTOMER_ID).orderBy(F.desc("reviewed_at")))
print(f"Wrote {DECISION} for {CUSTOMER_ID}")
