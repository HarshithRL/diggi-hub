# Databricks notebook source
# MAGIC %md
# MAGIC # 10 Generate grounded recommendations
# MAGIC Uses Databricks AI (`ai_query` / foundation model) to draft retention actions
# MAGIC strictly from numbered evidence. Writes `harshith_r.ai_module.case_recommendation`.
# MAGIC
# MAGIC Rules: every claim must cite an evidence ID; if evidence is thin, say so;
# MAGIC never invent facts; never use future labels or answer keys.

# COMMAND ----------

import json
import re
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    DoubleType,
    TimestampType,
    ArrayType,
)

CATALOG = "harshith_r"
AI = "ai_module"
MODEL = "system.ai.claude-sonnet-5-5"  # Diggibyte AI gateway Claude Sonnet 5.5
MAX_CUSTOMERS = 50  # keep AI spend bounded


def tbl(schema, name):
    return f"{CATALOG}.{schema}.{name}"


spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{AI}")

APPROVED_ACTIONS = [
    "schedule_am_call",
    "offer_delivery_recovery_plan",
    "investigate_quality_batch",
    "review_open_quotes",
    "resolve_payment_overdue",
    "monitor_only",
]

SYSTEM_RULES = """You are a retention analyst for Northvale manufacturing.
Write a short recommendation (max 120 words) using ONLY the numbered evidence provided.
Every factual claim must cite an evidence id like [E1].
If evidence is missing or weak, say so explicitly.
Choose exactly one suggested_action from: {actions}.
Respond as compact JSON with keys: suggested_action, recommendation_text, cited_evidence_ids (array of strings like E1).
Do not invent numbers, plants, defects, or CRM notes that are not in the evidence.
""".format(
    actions=", ".join(APPROVED_ACTIONS)
)

# COMMAND ----------

# MAGIC %md ## Load evidence packs for High/Medium worklist customers

# COMMAND ----------

wl = (
    spark.table(tbl("gold", "mart_worklist"))
    .where("risk_band IN ('High', 'Medium')")
    .orderBy("priority_rank")
    .limit(MAX_CUSTOMERS)
    .select(
        "customer_id",
        "customer_name",
        "as_of_date",
        "risk_band",
        "churn_probability",
        "top_theme",
        "revenue_at_risk_eur",
        "overdue_amount_eur",
        "open_quote_value_eur",
        "am_name",
        "plant_name",
    )
)
ev = spark.table(tbl(AI, "case_evidence"))
keys = wl.select("customer_id", "as_of_date")
ev_f = ev.join(keys, ["customer_id", "as_of_date"], "inner")

packs = (
    ev_f.groupBy("customer_id", "as_of_date")
    .agg(
        F.concat_ws(
            "\n",
            F.collect_list(F.concat(F.col("evidence_id"), F.lit(": "), F.col("evidence_text"))),
        ).alias("evidence_block")
    )
    .join(wl, ["customer_id", "as_of_date"], "inner")
)

display(packs.limit(5))
print("customers to score:", packs.count())

# COMMAND ----------

# MAGIC %md ## Call foundation model per case (batched via pandas UDF fallback loop)

# COMMAND ----------


def parse_llm_json(text: str) -> dict:
    if text is None:
        return {
            "suggested_action": "monitor_only",
            "recommendation_text": "No model response; review evidence manually.",
            "cited_evidence_ids": [],
        }
    raw = text.strip()
    # strip markdown fences if present
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if m:
        raw = m.group(0)
    try:
        obj = json.loads(raw)
    except Exception:
        return {
            "suggested_action": "monitor_only",
            "recommendation_text": raw[:500],
            "cited_evidence_ids": re.findall(r"E\d+", text),
        }
    action = obj.get("suggested_action") or "monitor_only"
    if action not in APPROVED_ACTIONS:
        action = "monitor_only"
    cites = obj.get("cited_evidence_ids") or []
    if isinstance(cites, str):
        cites = re.findall(r"E\d+", cites)
    cites = [c if str(c).startswith("E") else f"E{c}" for c in cites]
    return {
        "suggested_action": action,
        "recommendation_text": str(obj.get("recommendation_text") or "")[:2000],
        "cited_evidence_ids": cites,
    }


rows = packs.toPandas()
results = []

for _, r in rows.iterrows():
    prompt = (
        f"{SYSTEM_RULES}\n\n"
        f"Customer: {r.customer_name} ({r.customer_id})\n"
        f"Risk band: {r.risk_band}; churn_probability: {r.churn_probability}; "
        f"top_theme: {r.top_theme}; revenue_at_risk_eur: {r.revenue_at_risk_eur}; "
        f"overdue_amount_eur: {r.overdue_amount_eur}; open_quote_value_eur: {r.open_quote_value_eur}; "
        f"am_name: {r.am_name}; plant_name: {r.plant_name}\n\n"
        f"Evidence:\n{r.evidence_block}\n"
    )
    llm_text = None
    evidence_ids = re.findall(r"E\d+", str(r.evidence_block))[:5]
    try:
        # Pass prompt as a column to avoid SQL-escaping issues with long evidence text
        spark.createDataFrame([(prompt,)], "prompt string").createOrReplaceTempView("_nv_prompt")
        llm_text = spark.sql(
            f"SELECT ai_query('{MODEL}', prompt) AS response FROM _nv_prompt"
        ).first()[0]
    except Exception as e1:
        # Grounded fallback if Claude / ai_query is unavailable
        llm_text = json.dumps(
            {
                "suggested_action": "monitor_only",
                "recommendation_text": (
                    f"AI endpoint unavailable ({type(e1).__name__}). "
                    "Use evidence pack manually."
                ),
                "cited_evidence_ids": evidence_ids,
            }
        )
        print(f"Claude/ai_query fallback for {r.customer_id}: {e1}")

    parsed = parse_llm_json(llm_text)
    # Validate cites against available evidence ids
    available = set(re.findall(r"E\d+", str(r.evidence_block)))
    cited = [c for c in parsed["cited_evidence_ids"] if c in available]
    if not cited:
        cited = sorted(available, key=lambda x: int(x[1:]))[:3]
    results.append(
        {
            "customer_id": r.customer_id,
            "customer_name": r.customer_name,
            "as_of_date": r.as_of_date,
            "risk_band": r.risk_band,
            "churn_probability": float(r.churn_probability) if r.churn_probability is not None else None,
            "revenue_at_risk_eur": float(r.revenue_at_risk_eur) if r.revenue_at_risk_eur is not None else None,
            "suggested_action": parsed["suggested_action"],
            "recommendation_text": parsed["recommendation_text"],
            "cited_evidence_ids": ",".join(cited),
            "model_name": MODEL,
        }
    )

schema = StructType(
    [
        StructField("customer_id", StringType()),
        StructField("customer_name", StringType()),
        StructField("as_of_date", StringType()),
        StructField("risk_band", StringType()),
        StructField("churn_probability", DoubleType()),
        StructField("revenue_at_risk_eur", DoubleType()),
        StructField("suggested_action", StringType()),
        StructField("recommendation_text", StringType()),
        StructField("cited_evidence_ids", StringType()),
        StructField("model_name", StringType()),
    ]
)

rec_df = spark.createDataFrame(results, schema=schema).withColumn(
    "as_of_date", F.to_date("as_of_date")
).withColumn("generated_at", F.current_timestamp())

rec_df.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(tbl(AI, "case_recommendation"))
out = {"table": tbl(AI, "case_recommendation"), "rows": rec_df.count()}
print(json.dumps(out, indent=2))
display(rec_df.orderBy(F.desc("revenue_at_risk_eur")).limit(20))
dbutils.notebook.exit(json.dumps(out))
