# Databricks notebook source
# MAGIC %md
# MAGIC # 07 Dashboard queries
# MAGIC Guide §7.1 datasets against `mart_*`, case/DQ strips, UC metric-view samples,
# MAGIC and agent recommendation previews.

# COMMAND ----------

import json

CATALOG = "harshith_r"
row_counts = {}

# COMMAND ----------

# MAGIC %md ## 1 KPIs today

# COMMAND ----------

q1 = spark.sql(f"SELECT * FROM {CATALOG}.gold.mart_portfolio_kpi")
display(q1)
row_counts["mart_portfolio_kpi"] = q1.count()

# COMMAND ----------

# MAGIC %md ## 2 Risk trend by month and region

# COMMAND ----------

q2 = spark.sql(f"""
SELECT as_of_date, region, high_risk_customers, revenue_at_risk_m_eur, actual_churn_rate, split
FROM {CATALOG}.gold.mart_risk_trend
ORDER BY as_of_date, region
""")
display(q2)
row_counts["mart_risk_trend"] = q2.count()

# COMMAND ----------

# MAGIC %md ## 3 Worklist: early warning first, then win-back (enriched)

# COMMAND ----------

q3 = spark.sql(f"""
SELECT priority_rank, action_type, customer_name, customer_type, tier, region,
       account_manager_id, am_name, team,
       churn_probability, risk_band, top_theme,
       annual_revenue_eur, revenue_at_risk_eur,
       overdue_amount_eur, open_quote_value_eur, rebate_agreement, payment_terms_days,
       shipping_plant, plant_name, capacity_index, customer_late_rate_90d,
       top_drivers, protective_drivers
FROM {CATALOG}.gold.mart_worklist
ORDER BY priority_rank
LIMIT 500
""")
display(q3)
row_counts["mart_worklist"] = spark.table(f"{CATALOG}.gold.mart_worklist").count()

# COMMAND ----------

# MAGIC %md ## 4 What drives risk

# COMMAND ----------

q4 = spark.sql(f"""
SELECT risk_band, theme, driver_mentions
FROM {CATALOG}.gold.mart_driver_themes
ORDER BY risk_band, driver_mentions DESC
""")
display(q4)
row_counts["mart_driver_themes"] = q4.count()

# COMMAND ----------

# MAGIC %md ## 5 Model vs baseline

# COMMAND ----------

q5 = spark.sql(f"""
SELECT model, metric, value
FROM {CATALOG}.gold.mart_model_quality
WHERE metric IN ('pr_auc', 'roc_auc', 'recall_at_top10pct', 'precision_at_top10pct', 'brier')
ORDER BY model, metric
""")
display(q5)
row_counts["mart_model_quality"] = q5.count()

# COMMAND ----------

# MAGIC %md ## 6 Operational signals

# COMMAND ----------

q6 = spark.sql(f"""
SELECT signal, month, dimension, value
FROM {CATALOG}.gold.mart_ops_signals
ORDER BY signal, month, dimension
""")
display(q6.limit(200))
row_counts["mart_ops_signals"] = q6.count()

# COMMAND ----------

# MAGIC %md ## 7 DQ health strip

# COMMAND ----------

q7 = spark.sql(f"""
SELECT section, dimension, status, value, expected_value, delta
FROM {CATALOG}.gold.mart_dq_health
ORDER BY section, dimension
""")
display(q7)
row_counts["mart_dq_health"] = q7.count()

# COMMAND ----------

# MAGIC %md ## 8 Case profile + drivers (inspect one High-risk account)

# COMMAND ----------

q8 = spark.sql(f"""
SELECT *
FROM {CATALOG}.gold.mart_case_profile
WHERE risk_band = 'High'
ORDER BY revenue_at_risk_eur DESC
LIMIT 20
""")
display(q8)
row_counts["mart_case_profile"] = spark.table(f"{CATALOG}.gold.mart_case_profile").count()

sample_cust = q8.limit(1).collect()
if sample_cust:
    cid = sample_cust[0]["customer_id"]
    asof = sample_cust[0]["as_of_date"]
    q8b = spark.sql(f"""
    SELECT rank, feature, theme, direction, shap_value, feature_value
    FROM {CATALOG}.gold.mart_case_drivers
    WHERE customer_id = '{cid}' AND as_of_date = DATE'{asof}'
    ORDER BY rank
    """)
    display(q8b)
    row_counts["mart_case_drivers_sample"] = q8b.count()
else:
    row_counts["mart_case_drivers_sample"] = 0

row_counts["mart_case_drivers"] = spark.table(f"{CATALOG}.gold.mart_case_drivers").count()

# COMMAND ----------

# MAGIC %md ## Semantic layer — metric views

# COMMAND ----------

q_mv1 = spark.sql(f"""
SELECT
  Region,
  MEASURE(`Customers Scored`) AS customers_scored,
  MEASURE(`High Risk Customers`) AS high_risk_customers,
  MEASURE(`High Risk Share`) AS high_risk_share,
  MEASURE(`Revenue At Risk Eur`) AS revenue_at_risk_eur
FROM {CATALOG}.gold.northvale_churn_risk
WHERE Split = 'score'
GROUP BY ALL
ORDER BY high_risk_customers DESC
""")
display(q_mv1)
row_counts["mv_churn_risk_by_region"] = q_mv1.count()

q_mv2 = spark.sql(f"""
SELECT
  `Shipping Plant`,
  MEASURE(`Deliveries`) AS deliveries,
  MEASURE(`Late Deliveries`) AS late_deliveries,
  MEASURE(`Late Delivery Rate`) AS late_delivery_rate
FROM {CATALOG}.gold.northvale_ops_delivery
GROUP BY ALL
ORDER BY late_delivery_rate DESC
LIMIT 20
""")
display(q_mv2)
row_counts["mv_ops_delivery_plants"] = q_mv2.count()

q_mv3 = spark.sql(f"""
SELECT
  `Defect Code`,
  MEASURE(`Quality Cases`) AS quality_cases,
  MEASURE(`Credit Note Eur`) AS credit_note_eur,
  MEASURE(`High Severity Cases`) AS high_severity_cases
FROM {CATALOG}.gold.northvale_ops_quality
GROUP BY ALL
ORDER BY quality_cases DESC
LIMIT 20
""")
display(q_mv3)
row_counts["mv_ops_quality"] = q_mv3.count()

q_mv4 = spark.sql(f"""
SELECT
  Status,
  MEASURE(`Quotes`) AS quotes,
  MEASURE(`Quote Value Eur`) AS quote_value_eur,
  MEASURE(`Won Quotes`) AS won_quotes
FROM {CATALOG}.gold.northvale_ops_commercial
GROUP BY ALL
ORDER BY quote_value_eur DESC
""")
display(q_mv4)
row_counts["mv_ops_commercial"] = q_mv4.count()

# COMMAND ----------

# MAGIC %md ## Agent recommendations (if ai_module tables exist)

# COMMAND ----------

try:
    q_rec = spark.sql(f"""
    SELECT customer_id, customer_name, risk_band, suggested_action, recommendation_text, cited_evidence_ids
    FROM {CATALOG}.ai_module.case_recommendation
    ORDER BY revenue_at_risk_eur DESC NULLS LAST
    LIMIT 50
    """)
    display(q_rec)
    row_counts["case_recommendation"] = spark.table(f"{CATALOG}.ai_module.case_recommendation").count()
except Exception as e:
    print(f"ai_module.case_recommendation not ready: {e}")
    row_counts["case_recommendation"] = 0

# COMMAND ----------

print(json.dumps(row_counts, indent=2))
dbutils.notebook.exit(json.dumps(row_counts))
