# Databricks notebook source
# MAGIC %md
# MAGIC # 06 Dashboard marts
# MAGIC Builds `harshith_r.gold.mart_*` tables for the dashboard (guide §7.1 plus
# MAGIC worklist enrichment, case drivers, and DQ health).
# MAGIC Reads ML gold outputs + `sliver` facts/dims + bronze DQ.

# COMMAND ----------

import json
from pyspark.sql import functions as F
from pyspark.sql.window import Window

CATALOG = "harshith_r"
SILVER = "sliver"
BRONZE = "bronze"


def tbl(schema, name):
    return f"{CATALOG}.{schema}.{name}"


counts = {}

# COMMAND ----------

# MAGIC %md ## Sources

# COMMAND ----------

pred = spark.table(tbl("gold", "ml_prediction"))
expl = spark.table(tbl("gold", "ml_explanation"))
metrics = spark.table(tbl("gold", "ml_model_metric"))

cust = spark.table(tbl(SILVER, "dim_customer")).select(
    "customer_id",
    "customer_name",
    "account_manager_id",
    "rebate_agreement",
    "payment_terms_days",
)
am = spark.table(tbl(SILVER, "dim_account_manager")).select(
    "account_manager_id",
    F.col("am_name").alias("am_name"),
    "team",
)
plant = spark.table(tbl(SILVER, "dim_plant")).select(
    F.col("plant_code").alias("shipping_plant"),
    "plant_name",
    "capacity_index",
)
delivery = spark.table(tbl(SILVER, "fact_delivery"))
quality = spark.table(tbl(SILVER, "fact_quality_case"))
invoice = spark.table(tbl(SILVER, "fact_invoice"))
quote = spark.table(tbl(SILVER, "fact_quote"))

# COMMAND ----------

# MAGIC %md ## mart_portfolio_kpi (latest score as-of)

# COMMAND ----------

score = pred.where("split = 'score'")
latest_asof = score.agg(F.max("as_of_date").alias("as_of_date")).collect()[0][0]
kpi_base = score.where(F.col("as_of_date") == latest_asof)
kpi = kpi_base.agg(
    F.lit(latest_asof).alias("as_of_date"),
    F.count("*").alias("customers_scored"),
    F.sum(F.when(F.col("risk_band") == "High", 1).otherwise(0)).alias("high_risk_customers"),
    F.sum(F.when(F.col("risk_band") == "Medium", 1).otherwise(0)).alias("medium_risk_customers"),
    F.round(
        F.sum(F.when(F.col("risk_band") == "High", F.col("annual_revenue_eur")).otherwise(0)) / 1e6,
        2,
    ).alias("high_risk_annual_revenue_m_eur"),
    F.round(F.sum("revenue_at_risk_eur") / 1e6, 2).alias("expected_revenue_at_risk_m_eur"),
)
kpi.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(tbl("gold", "mart_portfolio_kpi"))
counts["mart_portfolio_kpi"] = kpi.count()

# COMMAND ----------

# MAGIC %md ## mart_risk_trend

# COMMAND ----------

trend = (
    pred.groupBy("as_of_date", "region", "split")
    .agg(
        F.sum(F.when(F.col("risk_band") == "High", 1).otherwise(0)).alias("high_risk_customers"),
        F.round(F.sum("revenue_at_risk_eur") / 1e6, 3).alias("revenue_at_risk_m_eur"),
        F.round(F.avg(F.col("label_churn").cast("double")), 4).alias("actual_churn_rate"),
    )
    .orderBy("as_of_date", "region")
)
trend.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(tbl("gold", "mart_risk_trend"))
counts["mart_risk_trend"] = trend.count()

# COMMAND ----------

# MAGIC %md ## mart_worklist (enriched with AM, plant, overdue €, open quotes)

# COMMAND ----------

drivers = (
    expl.where("rank <= 3 AND direction = 'raises risk'")
    .groupBy("customer_id", "as_of_date")
    .agg(
        F.concat_ws(
            " | ",
            F.collect_list(F.concat_ws(": ", F.col("theme"), F.col("feature"))),
        ).alias("top_drivers")
    )
)

protective = (
    expl.where("rank <= 3 AND direction = 'lowers risk'")
    .groupBy("customer_id", "as_of_date")
    .agg(
        F.concat_ws(
            " | ",
            F.collect_list(F.concat_ws(": ", F.col("theme"), F.col("feature"))),
        ).alias("protective_drivers")
    )
)

# Prefer latest score as-of for the call list; fall back to latest test High/Medium if needed
work_base = pred.where(
    (F.col("split") == "score")
    | ((F.col("split").isin("test", "validation")) & (F.col("risk_band").isin("High", "Medium")))
)
w = Window.partitionBy("customer_id").orderBy(
    F.when(F.col("split") == "score", 0).otherwise(1).asc(),
    F.col("as_of_date").desc(),
)
work_core = (
    work_base.withColumn("_rn", F.row_number().over(w))
    .where("_rn = 1")
    .drop("_rn")
    .join(cust, "customer_id", "left")
    .join(am, "account_manager_id", "left")
    .join(drivers, ["customer_id", "as_of_date"], "left")
    .join(protective, ["customer_id", "as_of_date"], "left")
)

# Overdue invoice amount as known at as_of (paid_date null or after as_of, due by as_of)
overdue = (
    work_core.select("customer_id", "as_of_date")
    .join(invoice, "customer_id", "inner")
    .where(
        (F.col("due_date") <= F.col("as_of_date"))
        & (F.col("paid_date").isNull() | (F.col("paid_date") > F.col("as_of_date")))
    )
    .groupBy("customer_id", "as_of_date")
    .agg(F.round(F.sum("amount_eur"), 2).alias("overdue_amount_eur"))
)

# Open quotes known at as_of (status OPEN, quote dated on or before as_of)
open_quotes = (
    work_core.select("customer_id", "as_of_date")
    .join(quote, "customer_id", "inner")
    .where(
        (F.col("quote_date") <= F.col("as_of_date"))
        & (F.col("status") == "OPEN")
        & (F.col("valid_until").isNull() | (F.col("valid_until") >= F.col("as_of_date")))
    )
    .groupBy("customer_id", "as_of_date")
    .agg(F.round(F.sum("quote_value_eur"), 2).alias("open_quote_value_eur"))
)

# Dominant shipping plant + late rate over last 90 days before as_of
dl_win = Window.partitionBy("customer_id", "as_of_date").orderBy(F.desc("plant_deliveries"))
cust_delivery = (
    work_core.select("customer_id", "as_of_date")
    .join(delivery, "customer_id", "inner")
    .where(
        F.col("actual_delivery_date").isNotNull()
        & (F.col("actual_delivery_date") <= F.col("as_of_date"))
        & (F.col("actual_delivery_date") > F.date_sub(F.col("as_of_date"), 90))
    )
    .groupBy("customer_id", "as_of_date", "shipping_plant")
    .agg(
        F.count("*").alias("plant_deliveries"),
        F.round(F.avg(F.when(F.col("days_late") > 0, 1.0).otherwise(0.0)), 4).alias(
            "customer_late_rate_90d"
        ),
    )
    .withColumn("_rn", F.row_number().over(dl_win))
    .where("_rn = 1")
    .drop("_rn", "plant_deliveries")
    .join(plant, "shipping_plant", "left")
)

work = (
    work_core.join(overdue, ["customer_id", "as_of_date"], "left")
    .join(open_quotes, ["customer_id", "as_of_date"], "left")
    .join(cust_delivery, ["customer_id", "as_of_date"], "left")
    .withColumn(
        "action_type",
        F.when(F.col("label_churn") == 1, F.lit("win_back")).otherwise(F.lit("early_warning")),
    )
    .withColumn("overdue_amount_eur", F.coalesce(F.col("overdue_amount_eur"), F.lit(0.0)))
    .withColumn("open_quote_value_eur", F.coalesce(F.col("open_quote_value_eur"), F.lit(0.0)))
    .withColumn(
        "priority_rank",
        F.row_number().over(
            Window.orderBy(
                F.when(F.col("action_type") == "early_warning", 0).otherwise(1).asc(),
                F.col("revenue_at_risk_eur").desc_nulls_last(),
                F.col("churn_probability").desc_nulls_last(),
            )
        ),
    )
    .select(
        "priority_rank",
        "action_type",
        "customer_id",
        "customer_name",
        "customer_type",
        "tier",
        "region",
        "account_manager_id",
        "am_name",
        "team",
        "churn_probability",
        "risk_band",
        "top_theme",
        "annual_revenue_eur",
        "revenue_at_risk_eur",
        "overdue_amount_eur",
        "open_quote_value_eur",
        "rebate_agreement",
        "payment_terms_days",
        "shipping_plant",
        "plant_name",
        "capacity_index",
        "customer_late_rate_90d",
        "top_drivers",
        "protective_drivers",
        "as_of_date",
        "split",
    )
)
work.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(tbl("gold", "mart_worklist"))
counts["mart_worklist"] = work.count()

# COMMAND ----------

# MAGIC %md ## mart_driver_themes

# COMMAND ----------

themes = (
    pred.select("customer_id", "as_of_date", "risk_band")
    .join(expl.where("rank <= 3 AND direction = 'raises risk'"), ["customer_id", "as_of_date"], "inner")
    .groupBy("risk_band", "theme")
    .agg(F.count("*").alias("driver_mentions"))
    .orderBy("risk_band", F.desc("driver_mentions"))
)
themes.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(tbl("gold", "mart_driver_themes"))
counts["mart_driver_themes"] = themes.count()

# COMMAND ----------

# MAGIC %md ## mart_model_quality

# COMMAND ----------

mq = metrics.where(
    "metric IN ('pr_auc', 'roc_auc', 'recall_at_top10pct', 'precision_at_top10pct', 'brier', 'threshold')"
).select("model", "metric", "value", "split", "model_run_id")
mq.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(tbl("gold", "mart_model_quality"))
counts["mart_model_quality"] = mq.count()

# COMMAND ----------

# MAGIC %md ## mart_ops_signals

# COMMAND ----------

late = (
    delivery.where("actual_delivery_date IS NOT NULL")
    .withColumn("month", F.date_trunc("month", "actual_delivery_date").cast("date"))
    .groupBy("month", F.col("shipping_plant").alias("dimension"))
    .agg(
        F.round(F.avg(F.when(F.col("days_late") > 0, 1.0).otherwise(0.0)), 4).alias("value"),
    )
    .withColumn("signal", F.lit("late_delivery_rate"))
    .select("signal", "month", "dimension", "value")
)

qc = (
    quality.where("opened_date IS NOT NULL")
    .withColumn("month", F.date_trunc("month", "opened_date").cast("date"))
    .groupBy("month", F.col("defect_code").alias("dimension"))
    .agg(F.count("*").cast("double").alias("value"))
    .withColumn("signal", F.lit("quality_cases"))
    .select("signal", "month", "dimension", "value")
)

ops = late.unionByName(qc)
ops.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(tbl("gold", "mart_ops_signals"))
counts["mart_ops_signals"] = ops.count()

# COMMAND ----------

# MAGIC %md ## mart_case_drivers (full SHAP, both directions)

# COMMAND ----------

case_drivers = (
    expl.join(
        work.select("customer_id", "as_of_date").distinct(),
        ["customer_id", "as_of_date"],
        "inner",
    )
    .select(
        "customer_id",
        "as_of_date",
        "rank",
        "feature",
        "theme",
        "direction",
        "shap_value",
        "feature_value",
    )
)
case_drivers.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(
    tbl("gold", "mart_case_drivers")
)
counts["mart_case_drivers"] = case_drivers.count()

case_profile = work.select(
    "customer_id",
    "customer_name",
    "as_of_date",
    "risk_band",
    "churn_probability",
    "top_theme",
    "action_type",
    "revenue_at_risk_eur",
    "top_drivers",
    "protective_drivers",
    "am_name",
    "shipping_plant",
    "plant_name",
)
case_profile.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(
    tbl("gold", "mart_case_profile")
)
counts["mart_case_profile"] = case_profile.count()

# COMMAND ----------

# MAGIC %md ## mart_dq_health (bronze DQ + quarantine)

# COMMAND ----------

dq_parts = []

try:
    dq_summary = spark.table(tbl(BRONZE, "dq_source_summary")).select(
        F.lit("source_summary").alias("section"),
        F.concat_ws(".", "source_system", "entity").alias("dimension"),
        F.col("status").alias("status"),
        F.col("rows_landed").cast("double").alias("value"),
        F.col("expected_rows").cast("double").alias("expected_value"),
        F.col("row_delta").cast("double").alias("delta"),
    )
    dq_parts.append(dq_summary)
except Exception as e:
    print(f"dq_source_summary unavailable: {e}")

try:
    q_counts = (
        spark.table(tbl(SILVER, "quarantine"))
        .groupBy("source_table", "rule")
        .agg(F.count("*").cast("double").alias("value"))
        .select(
            F.lit("quarantine").alias("section"),
            F.concat_ws(" / ", "source_table", "rule").alias("dimension"),
            F.lit("QUARANTINED").alias("status"),
            F.col("value"),
            F.lit(None).cast("double").alias("expected_value"),
            F.lit(None).cast("double").alias("delta"),
        )
    )
    dq_parts.append(q_counts)
except Exception as e:
    print(f"quarantine unavailable: {e}")

if dq_parts:
    detail = dq_parts[0]
    for p in dq_parts[1:]:
        detail = detail.unionByName(p, allowMissingColumns=True)
else:
    detail = spark.createDataFrame(
        [],
        "section string, dimension string, status string, value double, expected_value double, delta double",
    )

# KPI rollup row
pass_n = detail.where("section = 'source_summary' AND status = 'PASS'").count()
under_n = detail.where("section = 'source_summary' AND status = 'UNDER'").count()
over_n = detail.where("section = 'source_summary' AND status = 'OVER'").count()
q_total = detail.where("section = 'quarantine'").agg(F.coalesce(F.sum("value"), F.lit(0.0))).first()[0]

kpi_row = spark.createDataFrame(
    [
        ("kpi", "sources_pass", "PASS", float(pass_n), None, None),
        ("kpi", "sources_under", "UNDER", float(under_n), None, None),
        ("kpi", "sources_over", "OVER", float(over_n), None, None),
        ("kpi", "quarantine_rows", "QUARANTINED", float(q_total or 0.0), None, None),
    ],
    "section string, dimension string, status string, value double, expected_value double, delta double",
)

dq_health = detail.unionByName(kpi_row, allowMissingColumns=True)
dq_health.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(tbl("gold", "mart_dq_health"))
counts["mart_dq_health"] = dq_health.count()

# COMMAND ----------

display(spark.createDataFrame([(k, v) for k, v in counts.items()], ["mart", "rows"]))
print(json.dumps(counts, indent=2))
dbutils.notebook.exit(json.dumps(counts))
