---
name: rca-exec
description: Portfolio root cause for the Chief Commercial Officer
---

# Portfolio root cause (CCO)

Question: where is revenue at risk, and is it systemic (one plant, one batch, one price move, or the market)?

## Procedure

1. Call `load_skill` only if not already loaded.
2. Call `root_cause` with role context (no single-customer focus unless asked).
3. Optionally `run_query` on allowlisted ids: `portfolio_kpi`, `churn_risk_by_region`, `churn_risk_by_theme`, `driver_themes`, `ops_delivery_monthly`, `ops_quality_monthly`, `france_trap_check`.
4. Answer with 3–6 numbers, each with a baseline. Call out S6 (France / Market) as a trap — not a retention push.
5. Action is budget allocation or an ops escalation, never a customer email.
6. For a dashboard, also `load_skill("dashboard-design")` then `emit_artifact` kind `dashboard` or `slides`.

## Forbidden

- Call briefs or account-level outreach drafts
- Inventing plant codes, defect codes, or revenue figures
