# Consumption

Captured: **2026-11-07 07:24 UTC**

Default filters only (no cross-filter selections).

## Bot Usage Metrics v2

Dataset: ds_bot_metrics

Rows returned: **1**

| total_conversations | total_agents | active_agents_30d | pct_active_agents | total_environments | avg_conversations_per_bot_day |
| --- | --- | --- | --- | --- | --- |
| 24372 | 406 | 180 | 44.3 | 13 | 5.35 |

### Values

- **total_conversations**: 24372
- **total_agents**: 406
- **active_agents_30d**: 180
- **pct_active_agents**: 44.3
- **total_environments**: 13
- **avg_conversations_per_bot_day**: 5.35

<details><summary>SQL</summary>

`sql
SELECT MEASURE(`total_conversations`) AS `total_conversations`, MEASURE(`total_agents`) AS `total_agents`, MEASURE(`active_agents_30d`) AS `active_agents_30d`, MEASURE(`pct_active_agents`) AS `pct_active_agents`, MEASURE(`total_environments`) AS `total_environments`, MEASURE(`avg_conversations_per_bot_day`) AS `avg_conversations_per_bot_day` FROM automation_d.silver.bot_usage_metrics
`
`
</details>

## Bot Usage MoM Growth

Dataset: ds_consumption_mom

Rows returned: **1**

| prior_month_conversations | last_full_month_conversations | mom_growth_pct |
| --- | --- | --- |
| 4590 | 4997 | 8.9 |

### Values

- **prior_month_conversations**: 4590
- **last_full_month_conversations**: 4997
- **mom_growth_pct**: 8.9

<details><summary>SQL</summary>

`sql
WITH monthly AS (
  SELECT
    DATE_TRUNC('MONTH', usage_date) AS month,
    SUM(conversations) AS convs
  FROM
    automation_d.silver.bot_usage
  GROUP BY
    DATE_TRUNC('MONTH', usage_date)
),
ref AS (
  SELECT
    DATE_TRUNC('MONTH', MAX(usage_date)) AS current_month
  FROM
    automation_d.silver.bot_usage
)
SELECT
  prev.convs AS prior_month_conversations,
  cur.convs AS last_full_month_conversations,
  ROUND((cur.convs - prev.convs) * 100.0 / prev.convs, 1) AS mom_growth_pct
FROM
  ref r
    JOIN monthly cur
      ON cur.month = ADD_MONTHS(r.current_month, -1)
    JOIN monthly prev
      ON prev.month = ADD_MONTHS(r.current_month, -2)
`
`
</details>

## Bot Usage Agent Detail with Status

Dataset: ds_consumption_agent_detail

Rows returned: **899**; showing first 25

| bot_name | environment | environment_type | usage_month | usage_quarter | quarter_label | conversations | usage_status | first_used | last_used | days_since_last_use | active_days | avg_conversations_per_bot_day |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PMO Director - Manizales Plant | Etex Group (default) (Upgrade) | Default environment | 2026-10-01T00:00:00.000Z | 2026-10-01T00:00:00.000Z | 2026 Q4 | 30 | Active (last 30 days) | 2026-10-02 | 2026-10-16 | 19 | 9 | 3.33 |
| ServerRDP | Etex Group (default) (Upgrade) | Default environment | 2026-11-01T00:00:00.000Z | 2026-10-01T00:00:00.000Z | 2026 Q4 | 31 | Active (last 30 days) | 2026-11-01 | 2026-11-04 | 0 | 4 | 7.75 |
| Test Agent - C2606-02180 | ETEX-POC-Training | Dev / Test / Other | 2026-06-01T00:00:00.000Z | 2026-04-01T00:00:00.000Z | 2026 Q2 | 2 | Dormant (60+ days) | 2026-06-12 | 2026-06-12 | 145 | 1 | 2.0 |
| Agent 5 - Lies | ETEX-POC-Training | Dev / Test / Other | 2025-09-01T00:00:00.000Z | 2025-07-01T00:00:00.000Z | 2025 Q3 | 6 | Dormant (60+ days) | 2025-09-17 | 2025-09-17 | 413 | 1 | 6.0 |
| Azure devops follow up | ETEX-COPILOT-PowerPlatform | Dev / Test / Other | 2026-11-01T00:00:00.000Z | 2026-10-01T00:00:00.000Z | 2026 Q4 | 1 | Active (last 30 days) | 2026-11-02 | 2026-11-02 | 2 | 1 | 1.0 |
| FA_InvoiceChatBOT | ETEX-POC-Training | Dev / Test / Other | 2026-09-01T00:00:00.000Z | 2026-07-01T00:00:00.000Z | 2026 Q3 | 16 | Idle (31-60 days) | 2026-09-16 | 2026-10-01 | 34 | 4 | 4.25 |
| Asesor Técnico grenzebach | Etex Group (default) (Upgrade) | Default environment | 2026-11-01T00:00:00.000Z | 2026-10-01T00:00:00.000Z | 2026 Q4 | 8 | Active (last 30 days) | 2026-11-03 | 2026-11-04 | 0 | 2 | 4.0 |
| Arbeitsstatus-Agent | Etex Group (default) (Upgrade) | Default environment | 2026-10-01T00:00:00.000Z | 2026-10-01T00:00:00.000Z | 2026 Q4 | 10 | Active (last 30 days) | 2026-10-28 | 2026-10-29 | 6 | 2 | 5.0 |
| Rokas_Agent | ETEX-POC-Training | Dev / Test / Other | 2025-10-01T00:00:00.000Z | 2025-10-01T00:00:00.000Z | 2025 Q4 | 2 | Dormant (60+ days) | 2025-10-19 | 2025-10-20 | 380 | 2 | 1.0 |
| Extraction weekly learnings | Etex Group (default) (Upgrade) | Default environment | 2026-10-01T00:00:00.000Z | 2026-10-01T00:00:00.000Z | 2026 Q4 | 1 | Active (last 30 days) | 2026-10-07 | 2026-10-07 | 28 | 1 | 1.0 |
| Agent 3 | ETEX-DEV-PowerPlatform | Dev / Test / Other | 2025-09-01T00:00:00.000Z | 2025-07-01T00:00:00.000Z | 2025 Q3 | 4 | Active (last 30 days) | 2025-09-07 | 2026-10-30 | 5 | 79 | 1.01 |
| Email Priority Assistant | Etex Group (default) (Upgrade) | Default environment | 2026-07-01T00:00:00.000Z | 2026-07-01T00:00:00.000Z | 2026 Q3 | 15 | Active (last 30 days) | 2026-07-06 | 2026-11-03 | 1 | 11 | 2.0 |
| BAU Reference Agent | Etex Group (default) (Upgrade) | Default environment | 2026-06-01T00:00:00.000Z | 2026-04-01T00:00:00.000Z | 2026 Q2 | 1 | Active (last 30 days) | 2026-06-22 | 2026-10-11 | 24 | 4 | 1.0 |
| Agent | ETEX-DEV-PowerPlatform | Dev / Test / Other | 2025-09-01T00:00:00.000Z | 2025-07-01T00:00:00.000Z | 2025 Q3 | 1 | Idle (31-60 days) | 2025-09-17 | 2026-10-01 | 34 | 9 | 1.45 |
| Real Estate Info Assistant 1 | ETEX-DEV-PowerPlatform | Dev / Test / Other | 2026-04-01T00:00:00.000Z | 2026-04-01T00:00:00.000Z | 2026 Q2 | 1 | Dormant (60+ days) | 2026-04-21 | 2026-04-21 | 197 | 1 | 1.0 |
| Sharepoint Explorer ITA | Etex Group (default) (Upgrade) | Default environment | 2025-10-01T00:00:00.000Z | 2025-10-01T00:00:00.000Z | 2025 Q4 | 6 | Dormant (60+ days) | 2025-10-23 | 2025-10-24 | 376 | 2 | 3.0 |
| Mahi-Automated Leave Request Approval Flow | ETEX-DEV-PowerPlatform | Dev / Test / Other | 2025-09-01T00:00:00.000Z | 2025-07-01T00:00:00.000Z | 2025 Q3 | 2 | Dormant (60+ days) | 2025-09-15 | 2025-09-16 | 414 | 2 | 1.0 |
| testing | Etex Group (default) (Upgrade) | Default environment | 2026-10-01T00:00:00.000Z | 2026-10-01T00:00:00.000Z | 2026 Q4 | 2 | Active (last 30 days) | 2026-10-05 | 2026-10-06 | 29 | 2 | 1.0 |
| Procurement Assistant -  Gauri | ETEX-DEV-PowerPlatform | Dev / Test / Other | 2026-07-01T00:00:00.000Z | 2026-07-01T00:00:00.000Z | 2026 Q3 | 138 | Dormant (60+ days) | 2026-07-03 | 2026-07-10 | 117 | 8 | 17.25 |
| IT helpdesk_LDE | ETEX-POC-Training | Dev / Test / Other | 2026-10-01T00:00:00.000Z | 2026-10-01T00:00:00.000Z | 2026 Q4 | 4 | Active (last 30 days) | 2026-10-27 | 2026-10-27 | 8 | 1 | 4.0 |
| SERVICE INTRO ; KT assistant | ETEX-COPILOT-PowerPlatform | Dev / Test / Other | 2026-09-01T00:00:00.000Z | 2026-07-01T00:00:00.000Z | 2026 Q3 | 8 | Active (last 30 days) | 2026-09-04 | 2026-10-19 | 16 | 5 | 1.8 |
| Agent PBI | Etex Group (default) (Upgrade) | Default environment | 2026-03-01T00:00:00.000Z | 2026-01-01T00:00:00.000Z | 2026 Q1 | 1 | Dormant (60+ days) | 2026-03-10 | 2026-03-10 | 239 | 1 | 1.0 |
| Email Organizer | ETEX-POC-Training | Dev / Test / Other | 2026-08-01T00:00:00.000Z | 2026-07-01T00:00:00.000Z | 2026 Q3 | 3 | Dormant (60+ days) | 2026-08-19 | 2026-08-19 | 77 | 1 | 3.0 |
| People leadership Copilot | Etex Group (default) (Upgrade) | Default environment | 2026-09-01T00:00:00.000Z | 2026-07-01T00:00:00.000Z | 2026 Q3 | 20 | Active (last 30 days) | 2026-09-10 | 2026-10-05 | 30 | 3 | 7.33 |
| Etex Real Estate Chatbot | ETEX-DEV-PowerPlatform | Dev / Test / Other | 2026-03-01T00:00:00.000Z | 2026-01-01T00:00:00.000Z | 2026 Q1 | 4 | Dormant (60+ days) | 2026-03-16 | 2026-03-17 | 232 | 2 | 2.0 |

<details><summary>SQL</summary>

`sql
WITH ref AS (
  SELECT
    MAX(usage_date) AS max_dt
  FROM
    automation_d.silver.bot_usage
),
bot_status AS (
  SELECT
    b.bot_name,
    CASE
      WHEN MAX(b.usage_date) >= DATE_SUB(r.max_dt, 30) THEN 'Active (last 30 days)'
      WHEN MAX(b.usage_date) >= DATE_SUB(r.max_dt, 60) THEN 'Idle (31-60 days)'
      ELSE 'Dormant (60+ days)'
    END AS usage_status,
    MIN(b.usage_date) AS first_used,
    MAX(b.usage_date) AS last_used,
    DATEDIFF(r.max_dt, MAX(b.usage_date)) AS days_since_last_use,
    COUNT(DISTINCT b.usage_date) AS active_days,
    ROUND(AVG(b.conversations), 2) AS avg_conversations_per_bot_day
  FROM
    automation_d.silver.bot_usage b CROSS JOIN ref r
  GROUP BY
    b.bot_name,
    r.max_dt
)
SELECT
  b.bot_name,
  b.environment,
  CASE
    WHEN b.environment LIKE '%PROD%' THEN 'Production'
    WHEN LOWER(b.environment) LIKE '%default%' THEN 'Default environment'
    ELSE 'Dev / Test / Other'
  END AS environment_type,
  DATE_TRUNC('MONTH', b.usage_date) AS usage_month,
  DATE_TRUNC('QUARTER', b.usage_date) AS usage_quarter,
  CONCAT(
    YEAR(DATE_TRUNC('QUARTER', b.usage_date)),
    ' Q',
    QUARTER(DATE_TRUNC('QUARTER', b.usage_date))
  ) AS quarter_label,
  SUM(b.conversations) AS conversations,
  s.usage_status,
  s.first_used,
  s.last_used,
  s.days_since_last_use,
  s.active_days,
  s.avg_conversations_per_bot_day
FROM
  automation_d.silver.bot_usage b
    JOIN bot_status s
      ON s.bot_name = b.bot_name
GROUP BY
  b.bot_name,
  b.environment,
  DATE_TRUNC('MONTH', b.usage_date),
  DATE_TRUNC('QUARTER', b.usage_date),
  s.usage_status,
  s.first_used,
  s.last_used,
  s.days_since_last_use,
  s.active_days,
  s.avg_conversations_per_bot_day
`
`
</details>

## Bot Usage Declining Agents

Dataset: ds_consumption_declining

Rows returned: **30**; showing first 25

| bot_name | prior_month | last_full_month | change_pct |
| --- | --- | --- | --- |
| PR_InvoiceChatBot | 18 | 0 | -100.0 |
| XTC Agent | 19 | 0 | -100.0 |
| HireX Loop PoC | 113 | 0 | -100.0 |
| Gipsita | 69 | 0 | -100.0 |
| DiegoValencia_Inovice (Test) | 11 | 0 | -100.0 |
| HiReX | 23 | 0 | -100.0 |
| Invoice Lookup Assistant | 35 | 0 | -100.0 |
| DIN Extractor | 17 | 0 | -100.0 |
| Skynet | 31 | 0 | -100.0 |
| Sales Force Agent 2.0 | 39 | 0 | -100.0 |
| Test_deployment_agent | 18 | 0 | -100.0 |
| Compass | 39 | 0 | -100.0 |
| Asistente de Análisis RFM | 42 | 0 | -100.0 |
| Work Day Planner | 199 | 2 | -99.0 |
| UiPath Alerts Bot | 296 | 6 | -98.0 |
| VoC Clientes Latam | 63 | 2 | -96.8 |
| Polaris Agent (SAP, SF) | 36 | 2 | -94.4 |
| FA_InvoiceChatBOT | 16 | 1 | -93.8 |
| Agent 13  - service contract checker | 15 | 1 | -93.3 |
| Invoice Support Assistant | 60 | 4 | -93.3 |
| People leadership Copilot | 20 | 2 | -90.0 |
| HireX Closed Loop | 284 | 37 | -87.0 |
| ETEX GL Assistant | 42 | 7 | -83.3 |
| Procurement User Query Assistant | 225 | 38 | -83.1 |
| Sales Force + Fiori Agent DE | 47 | 12 | -74.5 |

<details><summary>SQL</summary>

`sql
WITH ref AS (
  SELECT
    DATE_TRUNC('MONTH', MAX(usage_date)) AS current_month
  FROM
    automation_d.silver.bot_usage
),
agent_month AS (
  SELECT
    bot_name,
    DATE_TRUNC('MONTH', usage_date) AS month,
    SUM(conversations) AS convs
  FROM
    automation_d.silver.bot_usage
  GROUP BY
    bot_name,
    DATE_TRUNC('MONTH', usage_date)
)
SELECT
  cur.bot_name,
  prev.convs AS prior_month,
  COALESCE(cur2.convs, 0) AS last_full_month,
  ROUND((COALESCE(cur2.convs, 0) - prev.convs) * 100.0 / prev.convs, 1) AS change_pct
FROM
  (
    SELECT DISTINCT
      bot_name
    FROM
      agent_month
  ) cur
    CROSS JOIN ref r
    JOIN agent_month prev
      ON prev.bot_name = cur.bot_name
      AND prev.month = ADD_MONTHS(r.current_month, -2)
    LEFT JOIN agent_month cur2
      ON cur2.bot_name = cur.bot_name
      AND cur2.month = ADD_MONTHS(r.current_month, -1)
WHERE
  prev.convs >= 10
  AND COALESCE(cur2.convs, 0) < prev.convs * 0.5
ORDER BY
  change_pct
`
`
</details>

## Bot Usage Abandoned Agents

Dataset: ds_consumption_abandoned

Rows returned: **30**; showing first 25

| bot_name | lifetime_conversations | lifetime_active_days | last_used | days_since_last_use |
| --- | --- | --- | --- | --- |
| TopDesk Operations | 285 | 30 | 2026-02-27 | 250 |
| XTC Agent | 242 | 92 | 2026-09-04 | 61 |
| ETEX-GenAI-PoC-Teams-Bot-v1 | 233 | 29 | 2024-03-19 | 960 |
| Etex Knowledge Base - POC | 230 | 34 | 2026-01-30 | 278 |
| Asistente de Análisis RFM | 186 | 18 | 2026-09-04 | 61 |
| Real Estate Chatbot | 139 | 30 | 2026-05-08 | 180 |
| Procurement Assistant -  Gauri | 138 | 8 | 2026-07-10 | 117 |
| Etex Real Estate Child Chatbot | 132 | 23 | 2026-04-16 | 202 |
| PROCURA | 117 | 3 | 2026-04-28 | 190 |
| Fire Test Assistant | 111 | 8 | 2025-11-20 | 349 |
| Cross Selling Colombia - Prueba | 86 | 16 | 2026-09-04 | 61 |
| Copilot 1 | 85 | 11 | 2024-01-17 | 1022 |
| Purchase Requisition Assistant | 69 | 23 | 2026-06-29 | 128 |
| App Guru | 67 | 28 | 2026-08-28 | 68 |
| Analista Cross Selling Colombia | 63 | 5 | 2026-05-26 | 162 |
| Contract Assistant | 53 | 4 | 2026-07-09 | 118 |
| HUR-C14_2 Internal Audit Testing Leavers | 53 | 9 | 2026-06-29 | 128 |
| Sustainability Impact AI Agent | 51 | 12 | 2026-04-29 | 189 |
| Project Info Search Assistant | 49 | 8 | 2026-08-20 | 76 |
| Pricing Approval Tool | 46 | 3 | 2026-07-21 | 106 |
| ROSA | 45 | 8 | 2024-02-23 | 985 |
| GenAI Sample BOT | 41 | 11 | 2026-02-27 | 250 |
| Copilot Credit - Dev | 39 | 5 | 2026-08-19 | 77 |
| Analista VoC | 37 | 9 | 2026-07-24 | 103 |
| Chatbot-HR | 33 | 7 | 2026-07-12 | 115 |

<details><summary>SQL</summary>

`sql
WITH ref AS (
  SELECT
    MAX(usage_date) AS max_dt
  FROM
    automation_d.silver.bot_usage
)
SELECT
  b.bot_name,
  SUM(b.conversations) AS lifetime_conversations,
  COUNT(DISTINCT b.usage_date) AS lifetime_active_days,
  MAX(b.usage_date) AS last_used,
  DATEDIFF(r.max_dt, MAX(b.usage_date)) AS days_since_last_use
FROM
  automation_d.silver.bot_usage b CROSS JOIN ref r
GROUP BY
  b.bot_name,
  r.max_dt
HAVING
  SUM(b.conversations) >= 20
  AND MAX(b.usage_date) < DATE_SUB(r.max_dt, 60)
ORDER BY
  lifetime_conversations DESC
`
`
</details>

