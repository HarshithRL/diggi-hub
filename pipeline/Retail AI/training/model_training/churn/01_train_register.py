# Databricks notebook source
# MAGIC %md
# MAGIC # Churn XGBoost: Optuna HPO → calibrate → register `@prod`
# MAGIC Trains a calibrated XGBoost churn classifier on `harshith_r.gold.ml_training_set`,
# MAGIC registers `harshith_r.gold.churn_xgb`, and points the movable `@prod` alias at the new version.
# MAGIC Calibration thresholds and the isotonic calibrator are logged as artifacts for the SHAP/score notebook.

# COMMAND ----------

import json
import pickle
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import mlflow
import optuna
import xgboost as xgb
from mlflow.tracking import MlflowClient
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss, precision_score, recall_score

CATALOG = "harshith_r"
EXPERIMENT = "/Users/harshith.r@diggibyte.com/Retail AI/mlflow/northvale_churn"
MODEL_NAME = f"{CATALOG}.gold.churn_xgb"
SEED = 42
HIGH_SHARE = 0.15
MEDIUM_SHARE = 0.25
N_TRIALS = 10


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
FEATURES = list(X_all.columns)
parts = {s: df.index[df.split == s] for s in ["train", "validation", "test", "score"]}
y = df["label_churn"]
Xtr, ytr = X_all.loc[parts["train"]], y[parts["train"]]
Xva, yva = X_all.loc[parts["validation"]], y[parts["validation"]]
Xte, yte = X_all.loc[parts["test"]], y[parts["test"]]
spw = float((ytr == 0).sum() / max(1, (ytr == 1).sum()))
print({k: len(v) for k, v in parts.items()}, "| positive rate train:", round(ytr.mean(), 3), "| spw:", round(spw, 2))

# COMMAND ----------

# MAGIC %md ## Optuna HPO (nested runs) → retrain best → register

# COMMAND ----------

mlflow.set_registry_uri("databricks-uc")
mlflow.set_experiment(EXPERIMENT)
# Autolog without registered_model_name so every trial does not mint a UC version
mlflow.xgboost.autolog(log_input_examples=False, log_models=False, silent=True)
optuna.logging.set_verbosity(optuna.logging.WARNING)


def objective(trial):
    params = dict(
        n_estimators=trial.suggest_int("n_estimators", 200, 800),
        learning_rate=trial.suggest_float("learning_rate", 0.01, 0.15, log=True),
        max_depth=trial.suggest_int("max_depth", 3, 7),
        subsample=trial.suggest_float("subsample", 0.6, 1.0),
        colsample_bytree=trial.suggest_float("colsample_bytree", 0.6, 1.0),
        min_child_weight=trial.suggest_int("min_child_weight", 1, 10),
        reg_lambda=trial.suggest_float("reg_lambda", 0.1, 5.0, log=True),
        eval_metric="aucpr",
        early_stopping_rounds=40,
        scale_pos_weight=spw,
        random_state=SEED,
        n_jobs=4,
    )
    with mlflow.start_run(run_name=f"trial_{trial.number}", nested=True):
        model = xgb.XGBClassifier(**params)
        model.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
        p_va = model.predict_proba(Xva)[:, 1]
        score = average_precision_score(yva, p_va)
        mlflow.log_params({k: v for k, v in params.items() if k != "eval_metric"})
        mlflow.log_metric("val_pr_auc", score)
        mlflow.log_metric("best_iteration", float(model.best_iteration))
        return score


with mlflow.start_run(run_name="churn_xgb_hpo") as parent:
    parent_run_id = parent.info.run_id
    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=SEED))
    study.optimize(objective, n_trials=N_TRIALS)
    mlflow.log_params({f"best_{k}": v for k, v in study.best_params.items()})
    mlflow.log_metric("best_val_pr_auc", study.best_value)

    best_params = dict(
        **study.best_params,
        eval_metric="aucpr",
        early_stopping_rounds=50,
        scale_pos_weight=spw,
        random_state=SEED,
        n_jobs=4,
    )

    with mlflow.start_run(run_name="churn_xgb_best", nested=True) as run:
        xg = xgb.XGBClassifier(**best_params)
        xg.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
        p_va = xg.predict_proba(Xva)[:, 1]
        calib = IsotonicRegression(out_of_bounds="clip").fit(p_va, yva)
        thr = capacity_threshold(calib.predict(p_va), HIGH_SHARE)
        thr_medium = capacity_threshold(calib.predict(p_va), HIGH_SHARE + MEDIUM_SHARE)
        p_te = calib.predict(xg.predict_proba(Xte)[:, 1])
        m = metrics(yte, p_te, thr)

        mlflow.log_params(
            {
                **{k: v for k, v in best_params.items() if k != "eval_metric"},
                "threshold_high": thr,
                "threshold_medium": thr_medium,
                "best_iteration": int(xg.best_iteration),
                "high_share": HIGH_SHARE,
                "medium_share": MEDIUM_SHARE,
            }
        )
        mlflow.log_metrics({f"test_{k}": v for k, v in m.items()})
        mlflow.log_metric("val_pr_auc", study.best_value)

        # Persist calibrator + feature list + thresholds for scoring / SHAP notebook
        tmp = Path(tempfile.mkdtemp())
        with open(tmp / "calibrator.pkl", "wb") as f:
            pickle.dump(calib, f)
        with open(tmp / "thresholds.json", "w") as f:
            json.dump(
                {
                    "threshold_high": thr,
                    "threshold_medium": thr_medium,
                    "features": FEATURES,
                    "high_share": HIGH_SHARE,
                    "medium_share": MEDIUM_SHARE,
                },
                f,
            )
        mlflow.log_artifact(str(tmp / "calibrator.pkl"), artifact_path="calibration")
        mlflow.log_artifact(str(tmp / "thresholds.json"), artifact_path="calibration")

        info = mlflow.xgboost.log_model(
            xg,
            artifact_path="model",
            input_example=Xte.head(5),
            registered_model_name=MODEL_NAME,
        )
        best_run_id = run.info.run_id
        test_metrics = m

client = MlflowClient(registry_uri="databricks-uc")
versions = client.search_model_versions(f"name='{MODEL_NAME}'")
latest = max(versions, key=lambda v: int(v.version))
client.set_registered_model_alias(MODEL_NAME, "prod", latest.version)

display(pd.DataFrame([test_metrics]).round(3))

out = {
    "model_name": MODEL_NAME,
    "model_version": latest.version,
    "alias": "prod",
    "parent_run_id": parent_run_id,
    "best_run_id": best_run_id,
    "best_val_pr_auc": float(study.best_value),
    "test_pr_auc": float(test_metrics["pr_auc"]),
    "test_roc_auc": float(test_metrics["roc_auc"]),
    "threshold_high": thr,
    "threshold_medium": thr_medium,
    "n_trials": N_TRIALS,
}
print(json.dumps(out, indent=2))
dbutils.notebook.exit(json.dumps(out))
