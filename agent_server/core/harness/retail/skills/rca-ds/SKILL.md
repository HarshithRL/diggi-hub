---
name: rca-ds
description: Score, calibration, and DQ root cause for the Model Owner
---

# Score root cause (Model Owner)

Question: can we trust the score, and is this signal account churn, S6 market, or population drift?

## Procedure

1. Call `root_cause` for model/DQ mode.
2. Optionally `run_query`: `model_quality`, `prediction_splits`, `calibration_bins`, `france_trap_check`, `dq_health`, `ops_delivery_monthly`, `ops_quality_monthly`.
3. Compare rule vs logistic vs calibrated XGBoost (`churn_xgb@prod`) on stored test metrics (PR-AUC, ROC-AUC, Brier, precision/recall at High).
4. Name the SHAP theme. Separate S6 and March 2026 late-delivery drift from account churn.
5. DQ `PASS` / `UNDER` / `OVER` and quarantine are trust signals, not retention actions.
6. Say when early warning is incomplete (causes often appear only weeks before orders drop).
7. Emit `worksheet` or `dashboard` for model quality — never a call brief.

## Forbidden

- Commercial outreach drafts
- Promoting `@prod` via tools (human decision)
