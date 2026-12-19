# Databricks notebook source
# MAGIC %md
# MAGIC # Baseline: rule gap + logistic regression
# MAGIC Reads `harshith_r.gold.ml_training_set`, evaluates a rule baseline and a class-weighted
# MAGIC logistic regression, registers the logistic model to Unity Catalog, and writes test
# MAGIC metrics to `harshith_r.gold.ml_model_metric`.
# MAGIC
# MAGIC | Approach | Role |
# MAGIC |---|---|
# MAGIC | Rule: `gap_vs_typical` | Sales-manager baseline (no UC model) |
# MAGIC | Logistic regression | Interpretable baseline → `harshith_r.gold.churn_baseline_logreg@prod` |

# COMMAND ----------

import json
import numpy as np
import pandas as pd
import mlflow
from mlflow.tracking import MlflowClient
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
MODEL_NAME = f"{CATALOG}.gold.churn_baseline_logreg"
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

# MAGIC %md ## Load training set

# COMMAND ----------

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
print({k: len(v) for k, v in parts.items()}, "| positive rate train:", round(ytr.mean(), 3))

# COMMAND ----------

# MAGIC %md ## Train + register

# COMMAND ----------

mlflow.set_registry_uri("databricks-uc")
mlflow.set_experiment(EXPERIMENT)
results = {}

with mlflow.start_run(run_name="baseline_parent") as parent:
    parent_run_id = parent.info.run_id

    # 1) rule baseline
    with mlflow.start_run(run_name="rule_gap", nested=True):
        rule = lambda X: (X["gap_vs_typical"].fillna(10).clip(0, 10) / 10).values
        thr_rule = capacity_threshold(rule(Xva), HIGH_SHARE)
        m_rule = metrics(yte, rule(Xte), thr_rule)
        mlflow.log_params(dict(model="rule_gap", threshold=thr_rule, high_share=HIGH_SHARE))
        mlflow.log_metrics({f"test_{k}": v for k, v in m_rule.items()})
        results["rule_gap"] = dict(threshold=thr_rule, **m_rule)

    # 2) logistic regression → UC
    with mlflow.start_run(run_name="logreg_baseline", nested=True) as run:
        lr = make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True),
            StandardScaler(),
            LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED),
        )
        lr.fit(Xtr, ytr)
        p_va = lr.predict_proba(Xva)[:, 1]
        thr = capacity_threshold(p_va, HIGH_SHARE)
        thr_medium = capacity_threshold(p_va, HIGH_SHARE + MEDIUM_SHARE)
        p_te = lr.predict_proba(Xte)[:, 1]
        m = metrics(yte, p_te, thr)
        mlflow.log_params(
            dict(
                model="logistic_regression",
                class_weight="balanced",
                threshold_high=thr,
                threshold_medium=thr_medium,
                high_share=HIGH_SHARE,
                medium_share=MEDIUM_SHARE,
            )
        )
        mlflow.log_metrics({f"test_{k}": v for k, v in m.items()})
        mlflow.sklearn.log_model(
            lr,
            artifact_path="model",
            input_example=Xte.head(5),
            registered_model_name=MODEL_NAME,
        )
        results["logistic_regression"] = dict(threshold=thr, **m)
        logreg_run_id = run.info.run_id

client = MlflowClient(registry_uri="databricks-uc")
versions = client.search_model_versions(f"name='{MODEL_NAME}'")
latest = max(versions, key=lambda v: int(v.version))
client.set_registered_model_alias(MODEL_NAME, "prod", latest.version)

comparison = pd.DataFrame(results).T.round(3)
display(comparison.reset_index().rename(columns={"index": "model"}))

# COMMAND ----------

# MAGIC %md ## Write baseline metrics to gold

# COMMAND ----------

mm = comparison.reset_index().rename(columns={"index": "model"}).melt(
    id_vars="model", var_name="metric"
)
mm["split"] = "test"
mm["model_run_id"] = logreg_run_id
spark.createDataFrame(mm).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(
    tbl("gold", "ml_model_metric")
)

out = {
    "model_name": MODEL_NAME,
    "model_version": latest.version,
    "alias": "prod",
    "parent_run_id": parent_run_id,
    "logreg_run_id": logreg_run_id,
    "test_pr_auc": float(results["logistic_regression"]["pr_auc"]),
    "test_roc_auc": float(results["logistic_regression"]["roc_auc"]),
    "rule_test_pr_auc": float(results["rule_gap"]["pr_auc"]),
}
print(json.dumps(out, indent=2))
dbutils.notebook.exit(json.dumps(out))
