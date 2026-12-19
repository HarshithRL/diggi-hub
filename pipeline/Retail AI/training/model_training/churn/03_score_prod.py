# Databricks notebook source
# MAGIC %md
# MAGIC # Pipeline score: `churn_xgb@prod` → gold predictions + SHAP
# MAGIC Batch-scores `harshith_r.gold.ml_training_set` with the registered Unity Catalog model
# MAGIC `harshith_r.gold.churn_xgb@prod` (plus calibrator artifacts), writes explanations and metrics.
# MAGIC Used by the E2E job — flip `@prod` after retrain to change what this scores.

# COMMAND ----------

import json
import pickle
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import mlflow
import shap
import xgboost as xgb
from mlflow.tracking import MlflowClient
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    brier_score_loss,
    precision_score,
    recall_score,
)

CATALOG = "harshith_r"
EXPERIMENT = "/Users/harshith.r@diggibyte.com/Retail AI/mlflow/northvale_churn"
MODEL_NAME = f"{CATALOG}.gold.churn_xgb"
BASELINE_MODEL = f"{CATALOG}.gold.churn_baseline_logreg"
ANSWER_KEY = "/Volumes/harshith_r/bronze/answer_key/northvale/churn_truth.csv"
SEED = 42
HIGH_SHARE = 0.15
MEDIUM_SHARE = 0.25


def tbl(schema, name):
    return f"{CATALOG}.{schema}.{name}"


def metrics(y_true, p, thr):
    k = max(1, int(0.10 * len(p)))
    top = np.argsort(-p)[:k]
    pred = (p >= thr).astype(int)
    return dict(
        pr_auc=average_precision_score(y_true, p),
        roc_auc=roc_auc_score(y_true, p),
        recall_at_top10pct=float(y_true.iloc[top].sum() / max(1, y_true.sum())),
        precision_at_top10pct=float(y_true.iloc[top].mean()),
        precision_at_thr=precision_score(y_true, pred, zero_division=0),
        recall_at_thr=recall_score(y_true, pred, zero_division=0),
        flagged_share=float(pred.mean()),
        brier=brier_score_loss(y_true, np.clip(p, 0, 1)),
    )


def capacity_threshold(p, share):
    return float(np.quantile(p, 1 - share))

# COMMAND ----------

# MAGIC %md ## Load data + `@prod` model + calibrator

# COMMAND ----------

mlflow.set_registry_uri("databricks-uc")
mlflow.set_experiment(EXPERIMENT)

df = spark.table(tbl("gold", "ml_training_set")).toPandas()
df["as_of_date"] = pd.to_datetime(df["as_of_date"])
df = df[(df.split != "score") | (df.order_count_12m >= 3)].reset_index(drop=True)

CATS = ["customer_type", "tier", "region"]
DROP = [
    "customer_id",
    "as_of_date",
    "country",
    "label_churn",
    "future_value_90d",
    "baseline_value_90d",
    "split",
]
NUM = [c for c in df.columns if c not in DROP + CATS]
X_all = pd.get_dummies(df[NUM + CATS], columns=CATS, dtype=float).astype(float)
parts = {s: df.index[df.split == s] for s in ["train", "validation", "test", "score"]}
y = df["label_churn"]
Xtr, ytr = X_all.loc[parts["train"]], y[parts["train"]]
Xva, yva = X_all.loc[parts["validation"]], y[parts["validation"]]
Xte, yte = X_all.loc[parts["test"]], y[parts["test"]]

client = MlflowClient(registry_uri="databricks-uc")
prod_version = client.get_model_version_by_alias(MODEL_NAME, "prod")
model_uri = f"models:/{MODEL_NAME}@prod"
xg = mlflow.xgboost.load_model(model_uri)
XGB_RUN_ID = prod_version.run_id
MODEL_VERSION = prod_version.version

# Download calibrator + thresholds logged by the train notebook
art_dir = Path(tempfile.mkdtemp())
client.download_artifacts(XGB_RUN_ID, "calibration", str(art_dir))
with open(art_dir / "calibration" / "calibrator.pkl", "rb") as f:
    calib = pickle.load(f)
with open(art_dir / "calibration" / "thresholds.json") as f:
    thr_meta = json.load(f)
thr = float(thr_meta["threshold_high"])
thr_medium = float(thr_meta["threshold_medium"])
FEATURES = thr_meta.get("features") or list(X_all.columns)
# Align columns to training feature order (dummies can differ slightly)
for c in FEATURES:
    if c not in X_all.columns:
        X_all[c] = 0.0
X_all = X_all[FEATURES]
Xtr, Xva, Xte = X_all.loc[parts["train"]], X_all.loc[parts["validation"]], X_all.loc[parts["test"]]

print(f"Loaded {MODEL_NAME}@prod v{MODEL_VERSION} from run {XGB_RUN_ID}")

# COMMAND ----------

# MAGIC %md ## Evaluation scores (baseline vs churn)

# COMMAND ----------

results = {}

# Rule baseline (same definition as train notebooks)
rule = lambda X: (X["gap_vs_typical"].fillna(10).clip(0, 10) / 10).values
thr_rule = capacity_threshold(rule(Xva), HIGH_SHARE)
results["rule_gap"] = dict(threshold=thr_rule, **metrics(yte, rule(Xte), thr_rule))

# Logistic @prod if available; otherwise retrain for comparison metrics only
try:
    lr = mlflow.sklearn.load_model(f"models:/{BASELINE_MODEL}@prod")
    thr_lr = capacity_threshold(lr.predict_proba(Xva)[:, 1], HIGH_SHARE)
    results["logistic_regression"] = dict(
        threshold=thr_lr, **metrics(yte, lr.predict_proba(Xte)[:, 1], thr_lr)
    )
except Exception as e:
    print("Baseline @prod not found, fitting local logreg for comparison:", e)
    lr = make_pipeline(
        SimpleImputer(strategy="median", add_indicator=True),
        StandardScaler(),
        LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED),
    )
    lr.fit(Xtr, ytr)
    thr_lr = capacity_threshold(lr.predict_proba(Xva)[:, 1], HIGH_SHARE)
    results["logistic_regression"] = dict(
        threshold=thr_lr, **metrics(yte, lr.predict_proba(Xte)[:, 1], thr_lr)
    )

p_te = calib.predict(xg.predict_proba(Xte)[:, 1])
results["xgboost_calibrated"] = dict(threshold=thr, **metrics(yte, p_te, thr))

comparison = pd.DataFrame(results).T.round(3)
display(comparison.reset_index().rename(columns={"index": "model"}))

# Per-segment fairness check
seg = df.loc[parts["test"], ["customer_type"]].assign(y=yte.values, p=p_te)
display(
    seg.groupby("customer_type")
    .apply(
        lambda g: pd.Series(
            dict(
                rows=len(g),
                churn_rate=g.y.mean(),
                pr_auc=average_precision_score(g.y, g.p) if g.y.nunique() > 1 else np.nan,
                recall_at_thr=recall_score(g.y, (g.p >= thr).astype(int), zero_division=0),
            )
        )
    )
    .round(3)
    .reset_index()
)

# COMMAND ----------

# MAGIC %md ## SHAP explanations

# COMMAND ----------

THEMES = {
    "Ordering": [
        "orders_value_90d",
        "orders_value_12m_avg_90d",
        "order_value_trend",
        "order_count_90d",
        "order_count_12m",
        "days_since_last_order",
        "avg_order_gap_days",
        "gap_vs_typical",
    ],
    "Product mix": ["categories_12m", "categories_90d", "category_mix_change", "divisions_12m"],
    "Delivery": ["late_delivery_rate_90d", "in_full_rate_90d", "avg_days_late_90d", "delay_tickets_90d", "primary_plant_capacity_index"],
    "Quality": ["quality_cases_90d", "returns_90d", "high_severity_cases_90d", "credit_notes_eur_90d"],
    "Service": ["tickets_90d", "avg_csat_90d", "high_priority_tickets_90d"],
    "Commercial": ["quotes_90d", "quote_win_rate_90d", "max_price_increase_180d_pct", "quote_value_90d", "open_quote_value_eur"],
    "Payment": ["avg_days_overdue_90d", "overdue_invoices", "overdue_amount_eur_90d", "payment_terms_days", "rebate_agreement"],
    "Relationship": ["crm_contacts_90d", "days_since_last_contact", "dispute_flag_90d", "am_vacant"],
    "Market": ["construction_index", "construction_index_yoy"],
}
theme_of = {f: t for t, fs in THEMES.items() for f in fs}
theme_of.update({f: "Profile" for f in FEATURES if f not in theme_of})

explainer = shap.TreeExplainer(xg)
expl_idx = parts["validation"].append(parts["test"]).append(parts["score"])
sv = explainer.shap_values(X_all.loc[expl_idx])

glob = (
    pd.DataFrame({"feature": FEATURES, "mean_abs_shap": np.abs(sv).mean(0)})
    .assign(theme=lambda d: d.feature.map(theme_of))
    .sort_values("mean_abs_shap", ascending=False)
)
display(glob.head(20))
display(glob.groupby("theme").mean_abs_shap.sum().sort_values(ascending=False).reset_index())

TOP_K = 5
rows = []
Xe = X_all.loc[expl_idx]
for i, idx in enumerate(expl_idx):
    order = np.argsort(-np.abs(sv[i]))[:TOP_K]
    for rank, j in enumerate(order, 1):
        rows.append(
            (
                df.at[idx, "customer_id"],
                df.at[idx, "as_of_date"].date(),
                rank,
                FEATURES[j],
                theme_of[FEATURES[j]],
                None if pd.isna(Xe.iat[i, j]) else float(Xe.iat[i, j]),
                float(sv[i, j]),
                "raises risk" if sv[i, j] > 0 else "lowers risk",
            )
        )
expl = pd.DataFrame(
    rows,
    columns=[
        "customer_id",
        "as_of_date",
        "rank",
        "feature",
        "theme",
        "feature_value",
        "shap_value",
        "direction",
    ],
)
spark.createDataFrame(expl).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(
    tbl("gold", "ml_explanation")
)

# COMMAND ----------

# MAGIC %md ## Predictions and risk bands → gold

# COMMAND ----------

p_raw = xg.predict_proba(X_all.loc[expl_idx])[:, 1]
p_cal = np.clip(calib.predict(p_raw), 0.01, 0.97)
pred = df.loc[
    expl_idx,
    [
        "customer_id",
        "as_of_date",
        "split",
        "customer_type",
        "tier",
        "region",
        "country",
        "orders_value_12m_avg_90d",
        "label_churn",
    ],
].copy()
pred["as_of_date"] = pred.as_of_date.dt.date
pred["churn_probability_raw"], pred["churn_probability"] = p_raw, p_cal
pred["threshold_high"], pred["threshold_medium"] = thr, thr_medium
pred["risk_band"] = np.where(p_cal >= thr, "High", np.where(p_cal >= thr_medium, "Medium", "Low"))
pred["annual_revenue_eur"] = pred.orders_value_12m_avg_90d * 4
pred["revenue_at_risk_eur"] = pred.annual_revenue_eur * pred.churn_probability
top_theme = (
    expl[expl["rank"] <= 3]
    .query("direction == 'raises risk'")
    .groupby(["customer_id", "as_of_date"])
    .theme.agg(lambda s: s.iloc[0])
    .rename("top_theme")
)
pred = pred.join(top_theme, on=["customer_id", "as_of_date"])
pred["model_run_id"] = XGB_RUN_ID
pred["model_version"] = MODEL_VERSION
pred = pred.drop(columns="orders_value_12m_avg_90d")
spark.createDataFrame(pred).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(
    tbl("gold", "ml_prediction")
)

mm = comparison.reset_index().rename(columns={"index": "model"}).melt(
    id_vars="model", var_name="metric"
)
mm["split"], mm["model_run_id"] = "test", XGB_RUN_ID
spark.createDataFrame(mm).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(
    tbl("gold", "ml_model_metric")
)
display(pred[pred.split == "score"].groupby(["as_of_date", "risk_band"]).size().reset_index(name="customers"))

# COMMAND ----------

# MAGIC %md ## Answer-key check (evaluation only)

# COMMAND ----------

truth = pd.read_csv(ANSWER_KEY, dtype=str)
churned = truth[truth.effect.isin(["full_churn", "partial_churn"])][
    ["erp_customer_no", "story_id", "churn_month"]
]
churned["churn_month"] = pd.to_datetime(churned.churn_month + "-01")
t = pred[pred.split.isin(["validation", "test"])].merge(
    churned, left_on="customer_id", right_on="erp_customer_no"
)
t["as_of_date"] = pd.to_datetime(t.as_of_date)
gap = (t.churn_month - t.as_of_date).dt.days
t = t[(gap > 0) & (gap <= 90)]
expected = {
    "S1": "Delivery",
    "DELIVERY": "Delivery",
    "S3": "Quality",
    "QUALITY": "Quality",
    "S4": "Relationship",
    "S2": "Commercial",
    "S5": "Ordering",
    "RANDOM": None,
}
hit = t.groupby("story_id").apply(
    lambda g: pd.Series(
        dict(
            rows=len(g),
            flagged_high=(g.risk_band == "High").mean(),
            top_theme_most_common=g.top_theme.mode().iat[0] if g.top_theme.notna().any() else None,
            expected_theme=expected.get(g.name),
            expected_theme_share=(g.top_theme == expected.get(g.name)).mean()
            if expected.get(g.name)
            else np.nan,
        )
    )
).round(3)
display(hit.reset_index())

fr = pred[(pred.split == "test")].copy()
fr["no_churn_fr"] = fr.country.eq("FR") & ~fr.customer_id.isin(churned.erp_customer_no)
display(
    fr.groupby("no_churn_fr")
    .apply(lambda g: pd.Series(dict(rows=len(g), high_share=(g.risk_band == "High").mean())))
    .round(3)
    .reset_index()
)

out = {
    "model_name": MODEL_NAME,
    "model_version": MODEL_VERSION,
    "model_run_id": XGB_RUN_ID,
    "test_pr_auc": float(results["xgboost_calibrated"]["pr_auc"]),
    "test_roc_auc": float(results["xgboost_calibrated"]["roc_auc"]),
    "baseline_pr_auc": float(results["logistic_regression"]["pr_auc"]),
    "rule_pr_auc": float(results["rule_gap"]["pr_auc"]),
    "rows_scored": int(len(pred)),
    "score_high": int((pred[pred.split == "score"].risk_band == "High").sum()),
}
print(json.dumps(out, indent=2))
dbutils.notebook.exit(json.dumps(out))
