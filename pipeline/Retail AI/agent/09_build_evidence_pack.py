# Databricks notebook source
# MAGIC %md
# MAGIC # 09 Build evidence pack
# MAGIC Numbered, citable evidence per High/Medium worklist customer from SHAP,
# MAGIC deliveries, quality cases, and CRM notes. Writes `harshith_r.ai_module.case_evidence`.

# COMMAND ----------

import json
from pyspark.sql import functions as F
from pyspark.sql.window import Window

CATALOG = "harshith_r"
SILVER = "sliver"
AI = "ai_module"
MAX_CUSTOMERS = 200  # High/Medium only, capped for LLM cost
LOOKBACK_DAYS = 90


def tbl(schema, name):
    return f"{CATALOG}.{schema}.{name}"


spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{AI}")

# COMMAND ----------

work = (
    spark.table(tbl("gold", "mart_worklist"))
    .where("risk_band IN ('High', 'Medium')")
    .orderBy("priority_rank")
    .limit(MAX_CUSTOMERS)
)
work.createOrReplaceTempView("wl")

cust_asof = work.select("customer_id", "as_of_date", "customer_name", "risk_band", "revenue_at_risk_eur")

# COMMAND ----------

# MAGIC %md ## SHAP evidence

# COMMAND ----------

shap_e = (
    spark.table(tbl("gold", "mart_case_drivers"))
    .join(cust_asof.select("customer_id", "as_of_date"), ["customer_id", "as_of_date"], "inner")
    .select(
        "customer_id",
        "as_of_date",
        F.lit("shap").alias("evidence_type"),
        F.concat(
            F.lit("SHAP "),
            F.col("direction"),
            F.lit(": "),
            F.col("theme"),
            F.lit(" / "),
            F.col("feature"),
            F.lit(" = "),
            F.coalesce(F.col("feature_value").cast("string"), F.lit("null")),
            F.lit(" (shap="),
            F.round("shap_value", 4).cast("string"),
            F.lit(")"),
        ).alias("evidence_text"),
        F.col("rank").alias("sort_key"),
        F.col("theme").alias("theme"),
    )
)

# COMMAND ----------

# MAGIC %md ## Delivery evidence (last 90d)

# COMMAND ----------

dl = (
    cust_asof.join(spark.table(tbl(SILVER, "fact_delivery")), "customer_id", "inner")
    .where(
        F.col("actual_delivery_date").isNotNull()
        & (F.col("actual_delivery_date") <= F.col("as_of_date"))
        & (F.col("actual_delivery_date") > F.date_sub(F.col("as_of_date"), LOOKBACK_DAYS))
    )
    .groupBy("customer_id", "as_of_date", "shipping_plant")
    .agg(
        F.count("*").alias("n"),
        F.sum(F.when(F.col("days_late") > 0, 1).otherwise(0)).alias("late_n"),
        F.round(F.avg("days_late"), 2).alias("avg_days_late"),
    )
    .select(
        "customer_id",
        "as_of_date",
        F.lit("delivery").alias("evidence_type"),
        F.concat(
            F.lit("Deliveries plant "),
            F.col("shipping_plant"),
            F.lit(": "),
            F.col("late_n").cast("string"),
            F.lit("/"),
            F.col("n").cast("string"),
            F.lit(" late, avg days late "),
            F.col("avg_days_late").cast("string"),
        ).alias("evidence_text"),
        F.lit(10).alias("sort_key"),
        F.lit("Delivery").alias("theme"),
    )
)

# COMMAND ----------

# MAGIC %md ## Quality evidence

# COMMAND ----------

qc = (
    cust_asof.join(spark.table(tbl(SILVER, "fact_quality_case")), "customer_id", "inner")
    .where(
        F.col("opened_date").isNotNull()
        & (F.col("opened_date") <= F.col("as_of_date"))
        & (F.col("opened_date") > F.date_sub(F.col("as_of_date"), LOOKBACK_DAYS))
    )
    .groupBy("customer_id", "as_of_date", "defect_code", "severity")
    .agg(
        F.count("*").alias("n"),
        F.round(F.sum("credit_note_eur"), 2).alias("credit_eur"),
    )
    .select(
        "customer_id",
        "as_of_date",
        F.lit("quality").alias("evidence_type"),
        F.concat(
            F.lit("Quality "),
            F.coalesce(F.col("defect_code"), F.lit("UNKNOWN")),
            F.lit(" ("),
            F.coalesce(F.col("severity"), F.lit("n/a")),
            F.lit("): "),
            F.col("n").cast("string"),
            F.lit(" cases, credit €"),
            F.coalesce(F.col("credit_eur").cast("string"), F.lit("0")),
        ).alias("evidence_text"),
        F.lit(20).alias("sort_key"),
        F.lit("Quality").alias("theme"),
    )
)

# COMMAND ----------

# MAGIC %md ## CRM note evidence (subject + note_text)

# COMMAND ----------

crm = (
    cust_asof.join(spark.table(tbl(SILVER, "fact_crm_interaction")), "customer_id", "inner")
    .where(
        F.col("interaction_date").isNotNull()
        & (F.col("interaction_date") <= F.col("as_of_date"))
        & (F.col("interaction_date") > F.date_sub(F.col("as_of_date"), LOOKBACK_DAYS))
        & (F.col("note_text").isNotNull() | F.col("subject").isNotNull())
    )
)
crm_w = Window.partitionBy("customer_id", "as_of_date").orderBy(F.desc("interaction_date"))
crm_e = (
    crm.withColumn("_rn", F.row_number().over(crm_w))
    .where("_rn <= 5")
    .select(
        "customer_id",
        "as_of_date",
        F.lit("crm").alias("evidence_type"),
        F.concat(
            F.lit("CRM "),
            F.col("interaction_date").cast("string"),
            F.lit(" ["),
            F.coalesce(F.col("interaction_type"), F.lit("note")),
            F.lit("]: "),
            F.coalesce(F.col("subject"), F.lit("")),
            F.lit(" — "),
            F.coalesce(F.col("note_text"), F.lit("")),
        ).alias("evidence_text"),
        (F.lit(30) + F.col("_rn")).alias("sort_key"),
        F.lit("Relationship").alias("theme"),
    )
)

# COMMAND ----------

# MAGIC %md ## Number evidence IDs and write

# COMMAND ----------

all_e = shap_e.unionByName(dl).unionByName(qc).unionByName(crm_e)
ew = Window.partitionBy("customer_id", "as_of_date").orderBy("sort_key", "evidence_type")
numbered = (
    all_e.withColumn("evidence_seq", F.row_number().over(ew))
    .withColumn("evidence_id", F.concat(F.lit("E"), F.col("evidence_seq").cast("string")))
    .join(
        cust_asof.select("customer_id", "as_of_date", "customer_name", "risk_band", "revenue_at_risk_eur"),
        ["customer_id", "as_of_date"],
        "left",
    )
    .withColumn("built_at", F.current_timestamp())
    .select(
        "customer_id",
        "customer_name",
        "as_of_date",
        "risk_band",
        "revenue_at_risk_eur",
        "evidence_id",
        "evidence_type",
        "theme",
        "evidence_text",
        "built_at",
    )
)

numbered.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(tbl(AI, "case_evidence"))
n_cust = numbered.select("customer_id").distinct().count()
out = {"table": tbl(AI, "case_evidence"), "rows": numbered.count(), "customers": n_cust}
print(json.dumps(out, indent=2))
display(numbered.orderBy("customer_id", "evidence_id").limit(50))
dbutils.notebook.exit(json.dumps(out))
