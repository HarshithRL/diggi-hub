---
name: dashboard-design
description: Layout rules for a dashboard artifact (one question, 3–6 numbers)
---

# Dashboard design (operating skill)

Load only when the user asks for a dashboard.

## Rules

- One question on the canvas (from the active role skill).
- 3–6 KPI tiles: each shows value, baseline, and a problem flag when the number needs attention.
- One main view: ranked list or bar series, at most 12 marks.
- Quiet colour; one warm flag on what needs action. No sentences on the canvas — labels and tooltips only.
- Range label (e.g. as-of date) beside the title.
- Numbers must come from tools already called this turn.

## Emit

Call `emit_artifact` with kind `dashboard`. Do not invent series. Cap KPIs at 6.
