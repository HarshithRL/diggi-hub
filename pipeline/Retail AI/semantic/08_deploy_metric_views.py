# Databricks notebook source
# MAGIC %md
# MAGIC # Deploy UC metric views (semantic layer)
# MAGIC Creates churn risk, delivery, quality, and commercial metric views in `harshith_r.gold`.

# COMMAND ----------

import json

CHURN_RISK_SQL = """
CREATE OR REPLACE VIEW harshith_r.gold.northvale_churn_risk
WITH METRICS
LANGUAGE YAML
AS $$
  version: 1.1
  source: harshith_r.gold.ml_prediction
  comment: "Northvale churn risk semantic metrics from calibrated model scores"
  dimensions:
    - name: As Of Date
      expr: as_of_date
    - name: Region
      expr: region
    - name: Risk Band
      expr: risk_band
    - name: Customer Type
      expr: customer_type
    - name: Tier
      expr: tier
    - name: Top Theme
      expr: top_theme
    - name: Split
      expr: split
  measures:
    - name: Customers Scored
      expr: COUNT(1)
    - name: High Risk Customers
      expr: COUNT(1) FILTER (WHERE risk_band = 'High')
    - name: Medium Risk Customers
      expr: COUNT(1) FILTER (WHERE risk_band = 'Medium')
    - name: Annual Revenue Eur
      expr: SUM(annual_revenue_eur)
    - name: Revenue At Risk Eur
      expr: SUM(revenue_at_risk_eur)
    - name: High Risk Share
      expr: "MEASURE(`High Risk Customers`) / MEASURE(`Customers Scored`)"
    - name: Avg Churn Probability
      expr: AVG(churn_probability)
$$
"""

OPS_DELIVERY_SQL = """
CREATE OR REPLACE VIEW harshith_r.gold.northvale_ops_delivery
WITH METRICS
LANGUAGE YAML
AS $$
  version: 1.1
  source: harshith_r.sliver.fact_delivery
  comment: "Northvale delivery operations metrics for churn root-cause context"
  dimensions:
    - name: Delivery Month
      expr: "DATE_TRUNC('MONTH', actual_delivery_date)"
    - name: Shipping Plant
      expr: shipping_plant
  measures:
    - name: Deliveries
      expr: COUNT(1)
    - name: Late Deliveries
      expr: COUNT(1) FILTER (WHERE days_late > 0)
    - name: Late Delivery Rate
      expr: "MEASURE(`Late Deliveries`) / MEASURE(`Deliveries`)"
    - name: Avg Days Late
      expr: AVG(days_late)
$$
"""

OPS_QUALITY_SQL = """
CREATE OR REPLACE VIEW harshith_r.gold.northvale_ops_quality
WITH METRICS
LANGUAGE YAML
AS $$
  version: 1.1
  source: harshith_r.sliver.fact_quality_case
  comment: "Northvale quality cases for churn root-cause context"
  dimensions:
    - name: Case Month
      expr: "DATE_TRUNC('MONTH', opened_date)"
    - name: Defect Code
      expr: defect_code
    - name: Severity
      expr: severity
  measures:
    - name: Quality Cases
      expr: COUNT(1)
    - name: Credit Note Eur
      expr: SUM(credit_note_eur)
    - name: High Severity Cases
      expr: COUNT(1) FILTER (WHERE severity = 'HIGH')
$$
"""

OPS_COMMERCIAL_SQL = """
CREATE OR REPLACE VIEW harshith_r.gold.northvale_ops_commercial
WITH METRICS
LANGUAGE YAML
AS $$
  version: 1.1
  source: harshith_r.sliver.fact_quote
  comment: "Northvale quote commercial metrics for churn root-cause context"
  dimensions:
    - name: Quote Month
      expr: "DATE_TRUNC('MONTH', quote_date)"
    - name: Status
      expr: status
    - name: Division Code
      expr: division_code
  measures:
    - name: Quotes
      expr: COUNT(1)
    - name: Quote Value Eur
      expr: SUM(quote_value_eur)
    - name: Won Quotes
      expr: COUNT(1) FILTER (WHERE status = 'WON')
    - name: Lost Quotes
      expr: COUNT(1) FILTER (WHERE status = 'LOST')
    - name: Win Rate
      expr: "MEASURE(`Won Quotes`) / nullif(MEASURE(`Won Quotes`) + MEASURE(`Lost Quotes`), 0)"
$$
"""

# COMMAND ----------

spark.sql(CHURN_RISK_SQL)
spark.sql(OPS_DELIVERY_SQL)
spark.sql(OPS_QUALITY_SQL)
spark.sql(OPS_COMMERCIAL_SQL)

# Smoke-test MEASURE queries
risk_sample = spark.sql("""
  SELECT
    `Risk Band`,
    MEASURE(`Customers Scored`) AS customers_scored,
    MEASURE(`High Risk Customers`) AS high_risk,
    MEASURE(`High Risk Share`) AS high_risk_share,
    MEASURE(`Revenue At Risk Eur`) AS revenue_at_risk
  FROM harshith_r.gold.northvale_churn_risk
  WHERE `Split` = 'score'
  GROUP BY ALL
  ORDER BY high_risk DESC
""")
display(risk_sample)

ops_sample = spark.sql("""
  SELECT
    `Shipping Plant`,
    MEASURE(`Deliveries`) AS deliveries,
    MEASURE(`Late Delivery Rate`) AS late_rate
  FROM harshith_r.gold.northvale_ops_delivery
  GROUP BY ALL
  ORDER BY late_rate DESC
  LIMIT 15
""")
display(ops_sample)

quality_sample = spark.sql("""
  SELECT
    `Defect Code`,
    MEASURE(`Quality Cases`) AS quality_cases,
    MEASURE(`Credit Note Eur`) AS credit_note_eur
  FROM harshith_r.gold.northvale_ops_quality
  GROUP BY ALL
  ORDER BY quality_cases DESC
  LIMIT 15
""")
display(quality_sample)

commercial_sample = spark.sql("""
  SELECT
    Status,
    MEASURE(`Quotes`) AS quotes,
    MEASURE(`Quote Value Eur`) AS quote_value_eur,
    MEASURE(`Win Rate`) AS win_rate
  FROM harshith_r.gold.northvale_ops_commercial
  GROUP BY ALL
  ORDER BY quote_value_eur DESC
""")
display(commercial_sample)

out = {
    "views": [
        "harshith_r.gold.northvale_churn_risk",
        "harshith_r.gold.northvale_ops_delivery",
        "harshith_r.gold.northvale_ops_quality",
        "harshith_r.gold.northvale_ops_commercial",
    ],
    "risk_band_rows": risk_sample.count(),
    "ops_plant_rows": ops_sample.count(),
    "quality_rows": quality_sample.count(),
    "commercial_rows": commercial_sample.count(),
}
print(json.dumps(out, indent=2))
dbutils.notebook.exit(json.dumps(out))
