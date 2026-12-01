# User Interactions

Captured: **2026-11-07 07:24 UTC**

Default filters only (no cross-filter selections).

## Copilot Analytics Metrics

Dataset: ds_copilot_metrics

Rows returned: **1**

| Unique Active Users | Total Interactions | Avg Interactions per User | BizChat M365 Interactions | Declarative Interactions | Custom Engine Interactions | Bing Interactions | Premium Interactions | Starter Interactions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4681 | 522862 | 111.6987823114719 | 484485 | 11637 | 5852 | 397280 | 129580 | 281241 |

### Values

- **Unique Active Users**: 4681
- **Total Interactions**: 522862
- **Avg Interactions per User**: 111.6987823114719
- **BizChat M365 Interactions**: 484485
- **Declarative Interactions**: 11637
- **Custom Engine Interactions**: 5852
- **Bing Interactions**: 397280
- **Premium Interactions**: 129580
- **Starter Interactions**: 281241

<details><summary>SQL</summary>

`sql
SELECT MEASURE(`Unique Active Users`) AS `Unique Active Users`, MEASURE(`Total Interactions`) AS `Total Interactions`, MEASURE(`Avg Interactions per User`) AS `Avg Interactions per User`, MEASURE(`BizChat M365 Interactions`) AS `BizChat M365 Interactions`, MEASURE(`Declarative Interactions`) AS `Declarative Interactions`, MEASURE(`Custom Engine Interactions`) AS `Custom Engine Interactions`, MEASURE(`Bing Interactions`) AS `Bing Interactions`, MEASURE(`Premium Interactions`) AS `Premium Interactions`, MEASURE(`Starter Interactions`) AS `Starter Interactions` FROM automation_d.silver.copilot_analytics_metrics
`
`
</details>

