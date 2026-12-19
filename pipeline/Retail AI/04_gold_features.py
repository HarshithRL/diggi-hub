# Databricks notebook source
# MAGIC %md
# MAGIC # 04 Gold: as-of grid, features, label, split
# MAGIC One row per **customer × month-end (as-of date)**. Every feature only uses events dated on or before the as-of date.
# MAGIC Reads curated tables from `harshith_r.sliver` and writes `harshith_r.gold.*`.
# MAGIC
# MAGIC | Table | Grain |
# MAGIC |---|---|
# MAGIC | `ml_asof_grid` | customer × month-end, from onboarding onward |
# MAGIC | `ml_feature_snapshot` | same grain, ~40 features (incl. overdue €, open quotes, plant capacity, rebate/terms) |
# MAGIC | `ml_label` | same grain, only where the 90-day future is fully observed |
# MAGIC | `ml_training_set` | features + label + split (train, validation, test, score) |

# COMMAND ----------

CATALOG = "harshith_r"
SOURCE_SCHEMA = "sliver"   # curated layer schema name in this workspace
HORIZON = 90            # days ahead we predict
DROP_THRESHOLD = 0.5    # churn = next 90 days below 50% of the 12-month run-rate AND of the same 90 days last year
MIN_PRIOR_ORDERS = 3    # eligibility
TRAIN_END, VALID_END = "2024-12-31", "2025-06-30"

def tbl(schema, name):
    return f"{CATALOG}.{schema}.{name}"

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.gold")
for t in ["dim_customer", "dim_product", "dim_plant", "fact_sales_order", "fact_sales_order_line", "fact_delivery",
          "fact_invoice", "fact_quote", "fact_quality_case", "fact_service_ticket", "fact_crm_interaction",
          "fact_price_event", "ext_market_index", "dim_account_owner_history"]:
    spark.table(tbl(SOURCE_SCHEMA, t)).createOrReplaceTempView(t)

def save(sql, name):
    spark.sql(sql).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(tbl("gold", name))
    spark.table(tbl("gold", name)).createOrReplaceTempView(name)
    return spark.table(tbl("gold", name))

data_end = spark.sql("SELECT max(order_date) FROM fact_sales_order").first()[0]
print("Last data date:", data_end)

# COMMAND ----------

# MAGIC %md ## As-of grid

# COMMAND ----------

save(f"""
SELECT c.customer_id, m.as_of_date
FROM dim_customer c
JOIN (SELECT date_sub(ms, 1) AS as_of_date
      FROM (SELECT explode(sequence(DATE'2022-01-01', add_months(trunc(DATE'{data_end}', 'MM'), 1), INTERVAL 1 MONTH)) AS ms)) m
  ON m.as_of_date >= c.onboarding_date
""", "ml_asof_grid")

# COMMAND ----------

# MAGIC %md ## Features: one block per source, each filtered to `event date <= as_of_date`

# COMMAND ----------

save(f"""
WITH o AS (   -- order behaviour, last 365 days
  SELECT g.customer_id, g.as_of_date,
    sum(CASE WHEN s.order_date > date_sub(g.as_of_date, 90) THEN s.net_value_eur END)            AS orders_value_90d,
    sum(s.net_value_eur) / (365 / 90.0)                                                           AS orders_value_12m_avg_90d,
    count(CASE WHEN s.order_date > date_sub(g.as_of_date, 90) THEN 1 END)                         AS order_count_90d,
    count(s.order_no)                                                                             AS order_count_12m,
    datediff(g.as_of_date, max(s.order_date))                                                     AS days_since_last_order,
    datediff(max(s.order_date), min(s.order_date)) / greatest(count(s.order_no) - 1, 1)           AS avg_order_gap_days
  FROM ml_asof_grid g
  LEFT JOIN fact_sales_order s
    ON s.customer_id = g.customer_id AND s.order_status <> 'CANCELLED'
   AND s.order_date > date_sub(g.as_of_date, 365) AND s.order_date <= g.as_of_date
  GROUP BY g.customer_id, g.as_of_date),
mix AS (      -- product breadth, last 365 vs 90 days
  SELECT g.customer_id, g.as_of_date,
    count(DISTINCT p.category_code)                                                               AS categories_12m,
    count(DISTINCT CASE WHEN s.order_date > date_sub(g.as_of_date, 90) THEN p.category_code END) AS categories_90d,
    count(DISTINCT p.division_code)                                                               AS divisions_12m
  FROM ml_asof_grid g
  JOIN fact_sales_order s ON s.customer_id = g.customer_id AND s.order_status <> 'CANCELLED'
   AND s.order_date > date_sub(g.as_of_date, 365) AND s.order_date <= g.as_of_date
  JOIN fact_sales_order_line l ON l.order_no = s.order_no
  JOIN dim_product p ON p.material_no = l.material_no
  GROUP BY g.customer_id, g.as_of_date),
dl AS (       -- delivery performance: only deliveries already completed by the as-of date
  SELECT g.customer_id, g.as_of_date,
    avg(CASE WHEN d.days_late > 0 THEN 1.0 ELSE 0.0 END) AS late_delivery_rate_90d,
    avg(CASE WHEN d.in_full THEN 1.0 ELSE 0.0 END)      AS in_full_rate_90d,
    avg(d.days_late)                                    AS avg_days_late_90d
  FROM ml_asof_grid g
  JOIN fact_delivery d ON d.customer_id = g.customer_id
   AND d.promised_date > date_sub(g.as_of_date, 90) AND d.actual_delivery_date <= g.as_of_date
  GROUP BY g.customer_id, g.as_of_date),
qc AS (
  SELECT g.customer_id, g.as_of_date,
    count(*)                                                   AS quality_cases_90d,
    count(CASE WHEN q.case_type = 'RETURN' THEN 1 END)         AS returns_90d,
    count(CASE WHEN q.severity = 'HIGH' THEN 1 END)            AS high_severity_cases_90d,
    sum(q.credit_note_eur)                                     AS credit_notes_eur_90d
  FROM ml_asof_grid g
  JOIN fact_quality_case q ON q.customer_id = g.customer_id
   AND q.opened_date > date_sub(g.as_of_date, 90) AND q.opened_date <= g.as_of_date
  GROUP BY g.customer_id, g.as_of_date),
tk AS (
  SELECT g.customer_id, g.as_of_date,
    count(*)                                                     AS tickets_90d,
    count(CASE WHEN t.category = 'DELIVERY_DELAY' THEN 1 END)    AS delay_tickets_90d,
    avg(t.csat_score)                                            AS avg_csat_90d
  FROM ml_asof_grid g
  JOIN fact_service_ticket t ON t.customer_id = g.customer_id
   AND t.opened_date > date_sub(g.as_of_date, 90) AND t.opened_date <= g.as_of_date
  GROUP BY g.customer_id, g.as_of_date),
qt AS (       -- quote outcomes known at the as-of date only (avoids leakage)
  SELECT g.customer_id, g.as_of_date,
    count(*) AS quotes_90d,
    count(CASE WHEN q.status = 'WON' AND s.order_date <= g.as_of_date THEN 1 END)    AS quotes_won_90d,
    count(CASE WHEN q.status = 'LOST' AND q.valid_until <= g.as_of_date THEN 1 END)  AS quotes_lost_90d,
    sum(q.quote_value_eur)                                                            AS quote_value_90d,
    sum(CASE WHEN q.status = 'OPEN'
              AND (q.valid_until IS NULL OR q.valid_until >= g.as_of_date)
             THEN q.quote_value_eur ELSE 0 END)                                       AS open_quote_value_eur
  FROM ml_asof_grid g
  JOIN fact_quote q ON q.customer_id = g.customer_id
   AND q.quote_date > date_sub(g.as_of_date, 90) AND q.quote_date <= g.as_of_date
  LEFT JOIN fact_sales_order s ON s.order_no = q.won_order_no
  GROUP BY g.customer_id, g.as_of_date),
pay AS (      -- payment behaviour on invoices due in the last 90 days, as known at the as-of date
  SELECT g.customer_id, g.as_of_date,
    avg(greatest(0, datediff(least(coalesce(i.paid_date, g.as_of_date), g.as_of_date), i.due_date))) AS avg_days_overdue_90d,
    count(CASE WHEN i.paid_date IS NULL OR i.paid_date > g.as_of_date THEN 1 END)                     AS overdue_invoices,
    sum(CASE WHEN i.paid_date IS NULL OR i.paid_date > g.as_of_date THEN i.amount_eur ELSE 0 END)     AS overdue_amount_eur_90d
  FROM ml_asof_grid g
  JOIN fact_invoice i ON i.customer_id = g.customer_id
   AND i.due_date > date_sub(g.as_of_date, 90) AND i.due_date <= g.as_of_date
  GROUP BY g.customer_id, g.as_of_date),
crm AS (
  SELECT g.customer_id, g.as_of_date,
    count(CASE WHEN i.interaction_date > date_sub(g.as_of_date, 90) THEN 1 END)                         AS crm_contacts_90d,
    datediff(g.as_of_date, max(i.interaction_date))                                                      AS days_since_last_contact,
    max(CASE WHEN i.interaction_date > date_sub(g.as_of_date, 90) AND i.contract_dispute THEN 1 ELSE 0 END) AS dispute_flag_90d
  FROM ml_asof_grid g
  JOIN fact_crm_interaction i ON i.customer_id = g.customer_id
   AND i.interaction_date > date_sub(g.as_of_date, 365) AND i.interaction_date <= g.as_of_date
  GROUP BY g.customer_id, g.as_of_date),
own AS (      -- is the account covered by an account manager at the as-of date?
  SELECT g.customer_id, g.as_of_date, max(CASE WHEN h.crm_account_id IS NULL THEN 1 ELSE 0 END) AS am_vacant
  FROM ml_asof_grid g JOIN dim_customer c ON c.customer_id = g.customer_id
  LEFT JOIN dim_account_owner_history h ON h.crm_account_id = c.crm_account_id
   AND h.valid_from <= g.as_of_date AND (h.valid_to IS NULL OR h.valid_to > g.as_of_date)
  GROUP BY g.customer_id, g.as_of_date),
mkt AS (      -- market context, only published figures
  SELECT g.customer_id, g.as_of_date, m0.construction_index,
         m0.construction_index / m12.construction_index - 1 AS construction_index_yoy
  FROM ml_asof_grid g JOIN dim_customer c ON c.customer_id = g.customer_id
  LEFT JOIN ext_market_index m0  ON m0.country = c.country  AND m0.month_start  = add_months(trunc(g.as_of_date, 'MM'), -1)
  LEFT JOIN ext_market_index m12 ON m12.country = c.country AND m12.month_start = add_months(trunc(g.as_of_date, 'MM'), -13)),
prc AS (      -- exceptional price increases (not the annual review) in the customer's region, last 180 days
  SELECT g.customer_id, g.as_of_date, max(e.change_pct) AS max_price_increase_180d_pct
  FROM ml_asof_grid g JOIN dim_customer c ON c.customer_id = g.customer_id
  JOIN fact_price_event e ON e.region = c.region AND e.reason <> 'Annual list price review'
   AND e.effective_date > date_sub(g.as_of_date, 180) AND e.effective_date <= g.as_of_date
  GROUP BY g.customer_id, g.as_of_date),
plt AS (      -- dominant shipping plant in last 90d completed deliveries + plant capacity
  SELECT customer_id, as_of_date, primary_plant_capacity_index FROM (
    SELECT g.customer_id, g.as_of_date, p.capacity_index AS primary_plant_capacity_index,
           row_number() OVER (PARTITION BY g.customer_id, g.as_of_date ORDER BY count(*) DESC) AS rn
    FROM ml_asof_grid g
    JOIN fact_delivery d ON d.customer_id = g.customer_id
     AND d.actual_delivery_date > date_sub(g.as_of_date, 90) AND d.actual_delivery_date <= g.as_of_date
    LEFT JOIN dim_plant p ON p.plant_code = d.shipping_plant
    GROUP BY g.customer_id, g.as_of_date, p.capacity_index
  ) x WHERE rn = 1),
tkp AS (      -- high-priority service tickets
  SELECT g.customer_id, g.as_of_date,
    count(CASE WHEN upper(t.priority) IN ('HIGH', 'CRITICAL', 'P1') THEN 1 END) AS high_priority_tickets_90d
  FROM ml_asof_grid g
  JOIN fact_service_ticket t ON t.customer_id = g.customer_id
   AND t.opened_date > date_sub(g.as_of_date, 90) AND t.opened_date <= g.as_of_date
  GROUP BY g.customer_id, g.as_of_date)
SELECT g.customer_id, g.as_of_date,
  c.customer_type, c.tier, c.region, c.country,
  CAST(months_between(g.as_of_date, c.onboarding_date) AS INT)                     AS tenure_months,
  coalesce(c.payment_terms_days, 0)                                                 AS payment_terms_days,
  CASE WHEN c.rebate_agreement THEN 1 ELSE 0 END                                    AS rebate_agreement,
  coalesce(o.orders_value_90d, 0)                                                   AS orders_value_90d,
  coalesce(o.orders_value_12m_avg_90d, 0)                                           AS orders_value_12m_avg_90d,
  coalesce(o.orders_value_90d, 0) / nullif(o.orders_value_12m_avg_90d, 0) - 1       AS order_value_trend,
  o.order_count_90d, o.order_count_12m,
  coalesce(o.days_since_last_order, 365)                                            AS days_since_last_order,
  o.avg_order_gap_days,
  coalesce(o.days_since_last_order, 365) / nullif(o.avg_order_gap_days, 0)          AS gap_vs_typical,
  coalesce(mix.categories_12m, 0) AS categories_12m, coalesce(mix.categories_90d, 0) AS categories_90d,
  coalesce(mix.categories_90d, 0) / nullif(mix.categories_12m, 0) - 1                AS category_mix_change,
  coalesce(mix.divisions_12m, 0) AS divisions_12m,
  dl.late_delivery_rate_90d, dl.in_full_rate_90d, dl.avg_days_late_90d,
  plt.primary_plant_capacity_index,
  coalesce(qc.quality_cases_90d, 0) AS quality_cases_90d, coalesce(qc.returns_90d, 0) AS returns_90d,
  coalesce(qc.high_severity_cases_90d, 0) AS high_severity_cases_90d, coalesce(qc.credit_notes_eur_90d, 0) AS credit_notes_eur_90d,
  coalesce(tk.tickets_90d, 0) AS tickets_90d, coalesce(tk.delay_tickets_90d, 0) AS delay_tickets_90d, tk.avg_csat_90d,
  coalesce(tkp.high_priority_tickets_90d, 0) AS high_priority_tickets_90d,
  coalesce(qt.quotes_90d, 0) AS quotes_90d,
  qt.quotes_won_90d / nullif(qt.quotes_won_90d + qt.quotes_lost_90d, 0)              AS quote_win_rate_90d,
  coalesce(qt.quote_value_90d, 0) AS quote_value_90d,
  coalesce(qt.open_quote_value_eur, 0) AS open_quote_value_eur,
  pay.avg_days_overdue_90d, coalesce(pay.overdue_invoices, 0) AS overdue_invoices,
  coalesce(pay.overdue_amount_eur_90d, 0) AS overdue_amount_eur_90d,
  coalesce(crm.crm_contacts_90d, 0) AS crm_contacts_90d, coalesce(crm.days_since_last_contact, 365) AS days_since_last_contact,
  coalesce(crm.dispute_flag_90d, 0) AS dispute_flag_90d, own.am_vacant,
  mkt.construction_index, mkt.construction_index_yoy,
  coalesce(prc.max_price_increase_180d_pct, 0) AS max_price_increase_180d_pct
FROM ml_asof_grid g
JOIN dim_customer c USING (customer_id)
LEFT JOIN o   USING (customer_id, as_of_date) LEFT JOIN mix USING (customer_id, as_of_date)
LEFT JOIN dl  USING (customer_id, as_of_date) LEFT JOIN qc  USING (customer_id, as_of_date)
LEFT JOIN tk  USING (customer_id, as_of_date) LEFT JOIN qt  USING (customer_id, as_of_date)
LEFT JOIN pay USING (customer_id, as_of_date) LEFT JOIN crm USING (customer_id, as_of_date)
LEFT JOIN own USING (customer_id, as_of_date) LEFT JOIN mkt USING (customer_id, as_of_date)
LEFT JOIN prc USING (customer_id, as_of_date) LEFT JOIN plt USING (customer_id, as_of_date)
LEFT JOIN tkp USING (customer_id, as_of_date)
""", "ml_feature_snapshot")

# COMMAND ----------

# MAGIC %md ## Label: only where the full 90-day future window has been observed (censoring rule)

# COMMAND ----------

save(f"""
SELECT g.customer_id, g.as_of_date, {HORIZON} AS horizon_days,
  sum(CASE WHEN s.order_date <= g.as_of_date THEN s.net_value_eur END) / (365 / 90.0)  AS baseline_value_90d,
  coalesce(sum(CASE WHEN s.order_date > g.as_of_date THEN s.net_value_eur END), 0)     AS future_value_90d,
  coalesce(sum(CASE WHEN s.order_date > date_sub(g.as_of_date, 365)
                     AND s.order_date <= date_sub(g.as_of_date, 275) THEN s.net_value_eur END), 0) AS same_window_last_year,
  count(DISTINCT CASE WHEN s.order_date <= g.as_of_date THEN s.order_no END)           AS prior_orders_12m
FROM ml_asof_grid g
LEFT JOIN fact_sales_order s
  ON s.customer_id = g.customer_id AND s.order_status <> 'CANCELLED'
 AND s.order_date > date_sub(g.as_of_date, 365) AND s.order_date <= date_add(g.as_of_date, {HORIZON})
WHERE date_add(g.as_of_date, {HORIZON}) <= DATE'{data_end}'
GROUP BY g.customer_id, g.as_of_date
""", "ml_label_raw")

save(f"""
SELECT *, prior_orders_12m >= {MIN_PRIOR_ORDERS} AS is_eligible,
       -- below half of the normal run-rate AND below half of the same season last year (removes seasonal false alarms)
       CAST(future_value_90d < {DROP_THRESHOLD} * baseline_value_90d
            AND future_value_90d < {DROP_THRESHOLD} * same_window_last_year AS INT) AS label_churn
FROM ml_label_raw
""", "ml_label")

# COMMAND ----------

# MAGIC %md ## Training set with a time-based split
# MAGIC Train on as-of dates up to the end of 2024, tune on the first half of 2025, test on later dates.
# MAGIC Rows without a label (the most recent 3 months) are the **score** set: these are the customers we predict today.

# COMMAND ----------

ts = save(f"""
SELECT f.*, l.label_churn, l.future_value_90d, l.baseline_value_90d,
  CASE WHEN l.customer_id IS NULL                 THEN 'score'
       WHEN f.as_of_date <= DATE'{TRAIN_END}'     THEN 'train'
       WHEN f.as_of_date <= DATE'{VALID_END}'     THEN 'validation'
       ELSE 'test' END AS split
FROM ml_feature_snapshot f
LEFT JOIN ml_label l USING (customer_id, as_of_date)
WHERE l.customer_id IS NULL OR l.is_eligible
""", "ml_training_set")

display(ts.groupBy("split").agg({"*": "count", "label_churn": "avg", "as_of_date": "max"}).orderBy("split"))

# COMMAND ----------

# Leakage tests: fail loudly if any rule is broken
from pyspark.sql import functions as F
mx = ts.groupBy("split").agg(F.min("as_of_date").alias("mn"), F.max("as_of_date").alias("mx")).collect()
r = {x["split"]: x for x in mx}
assert r["train"]["mx"] < r["validation"]["mn"] <= r["validation"]["mx"] < r["test"]["mn"], "split order broken"
assert spark.sql(f"SELECT max(as_of_date) FROM ml_label").first()[0] <= data_end - __import__('datetime').timedelta(days=HORIZON), "censoring broken"
assert ts.groupBy("customer_id", "as_of_date").count().where("count > 1").count() == 0, "duplicate grid rows"
print("leakage tests passed")
