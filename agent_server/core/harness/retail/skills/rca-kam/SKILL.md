---
name: rca-kam
description: Account root cause and call brief for the Key Account Manager
---

# Account root cause (KAM)

Question: why is this assigned account at risk, and what one approved action should I take?

## Procedure

1. Ensure a customer is selected (brief.selection or tool param).
2. Call `root_cause` for that customer (scoped to your AM book).
3. Optionally `run_query`: `case_profile`, `case_drivers`, `case_evidence_for_customer`, `case_recommendations_all`.
4. Explain using only returned evidence ids (`[E1]`…). One approved action from the closed menu.
5. Emit a `doc` call brief via `emit_artifact`. Do not restate the whole worklist. Do not invent field notes.

## Forbidden

- Portfolio totals or model-lab metrics
- Sending email; draft only
- Off-menu actions
