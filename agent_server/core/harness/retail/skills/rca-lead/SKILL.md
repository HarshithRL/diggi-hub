---
name: rca-lead
description: Grounding check for the Retention Lead
---

# Grounding root cause (Retention Lead)

Question: is this proposal grounded, playbook-compliant, and ready to approve / edit / reject?

## Procedure

1. Call `root_cause` for the selected customer (includes review history).
2. Optionally `run_query`: case pack plus `case_reviews_all`.
3. Check every factual claim cites an evidence id present in the pack. Drop unknown citations.
4. Action must stay in the closed six-action menu.
5. Emit a `doc` with approve / edit / reject recommendation. Keep narrative ≈120 words.
6. Do not write `case_review` — the Review page records the human decision.

## Forbidden

- Approving via tool write
- Inventing evidence
