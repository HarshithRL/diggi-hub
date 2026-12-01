# Usage & Adoption

Captured: **2026-11-07 07:24 UTC**

Default filters only (no cross-filter selections).

## Copilot Analytics Metrics

Dataset: ds_copilot_metrics

Rows returned: **1**

| Total Interactions | Unique Active Users | Avg Interactions per User | Unique Regions | Unique Environments | Interactions by Region | Avg Interactions per User by Region | Premium Interactions | Starter Interactions | Premium Share | Bing Interactions | Pct Using Bing | OpenAI Interactions | BizChat M365 Interactions | Declarative Interactions | Custom Engine Interactions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 522862 | 4681 | 111.6987823114719 | 7 | 8 | 521453 | 113.33470984568572 | 129580 | 281241 | 24.78282988627974 | 397280 | 75.98180781927162 | 423271 | 484485 | 11637 | 5852 |

### Values

- **Total Interactions**: 522862
- **Unique Active Users**: 4681
- **Avg Interactions per User**: 111.6987823114719
- **Unique Regions**: 7
- **Unique Environments**: 8
- **Interactions by Region**: 521453
- **Avg Interactions per User by Region**: 113.33470984568572
- **Premium Interactions**: 129580
- **Starter Interactions**: 281241
- **Premium Share**: 24.78282988627974
- **Bing Interactions**: 397280
- **Pct Using Bing**: 75.98180781927162
- **OpenAI Interactions**: 423271
- **BizChat M365 Interactions**: 484485
- **Declarative Interactions**: 11637
- **Custom Engine Interactions**: 5852

<details><summary>SQL</summary>

`sql
SELECT MEASURE(`Total Interactions`) AS `Total Interactions`, MEASURE(`Unique Active Users`) AS `Unique Active Users`, MEASURE(`Avg Interactions per User`) AS `Avg Interactions per User`, MEASURE(`Unique Regions`) AS `Unique Regions`, MEASURE(`Unique Environments`) AS `Unique Environments`, MEASURE(`Interactions by Region`) AS `Interactions by Region`, MEASURE(`Avg Interactions per User by Region`) AS `Avg Interactions per User by Region`, MEASURE(`Premium Interactions`) AS `Premium Interactions`, MEASURE(`Starter Interactions`) AS `Starter Interactions`, MEASURE(`Premium Share`) AS `Premium Share`, MEASURE(`Bing Interactions`) AS `Bing Interactions`, MEASURE(`Pct Using Bing`) AS `Pct Using Bing`, MEASURE(`OpenAI Interactions`) AS `OpenAI Interactions`, MEASURE(`BizChat M365 Interactions`) AS `BizChat M365 Interactions`, MEASURE(`Declarative Interactions`) AS `Declarative Interactions`, MEASURE(`Custom Engine Interactions`) AS `Custom Engine Interactions` FROM automation_d.silver.copilot_analytics_metrics
`
`
</details>

