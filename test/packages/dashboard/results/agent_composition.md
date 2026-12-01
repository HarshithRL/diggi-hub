# Agent Composition

Captured: **2026-11-07 07:24 UTC**

Default filters only (no cross-filter selections).

## Agent Utilization Used vs Dormant

Dataset: ds_add_adoption_utilization

Rows returned: **2**

| usage_category | agent_count |
| --- | --- |
| Used (credit-linked) | 142 |
| Dormant (no measurable credit) | 2781 |

<details><summary>SQL</summary>

`sql
SELECT 'Used (credit-linked)' AS usage_category,
                   MEASURE(used_agent_count) AS agent_count
            FROM automation_d.silver.metric_agent_governance
            UNION ALL
            SELECT 'Dormant (no measurable credit)', MEASURE(dormant_agent_count)
            FROM automation_d.silver.metric_agent_governance
`
`
</details>

## Agents by Orchestration

Dataset: ds_add_adoption_orchestration

Rows returned: **2**

| orchestration | agent_count |
| --- | --- |
| Generative | 2802 |
| Classic | 121 |

<details><summary>SQL</summary>

`sql
SELECT orchestration, COUNT(DISTINCT agent_key) AS agent_count
            FROM automation_d.silver.vw_agent_governance
            WHERE is_valid_agent
            GROUP BY orchestration
            ORDER BY agent_count DESC
`
`
</details>

## Agents by Model

Dataset: ds_add_adoption_model

Rows returned: **15**

| model | agent_count |
| --- | --- |
| Microsoft 365 Copilot | 2370 |
| Copilot Studio default | 234 |
| GPT-5.5 Chat | 90 |
| GPT-5 Chat | 78 |
| GPT-5.6 Reasoning | 56 |
| GPT 6 Sol | 55 |
| GPT 6 Astra | 10 |
| GPT 6.1 Sol | 9 |
| GPT-4.1 | 7 |
| GPT-5 Auto | 5 |
| GPT 6 Luna | 3 |
| GPT Chat Latest | 2 |
| GPT-5 Reasoning | 2 |
| GPT-4o | 1 |
| Claude Opus 5 | 1 |

<details><summary>SQL</summary>

`sql
SELECT model, COUNT(DISTINCT agent_key) AS agent_count
            FROM automation_d.silver.vw_agent_governance
            WHERE is_valid_agent
            GROUP BY model
            ORDER BY agent_count DESC
`
`
</details>

## Managed vs Unmanaged Environments

Dataset: ds_add_adoption_managed

Rows returned: **2**

| env_mgmt | agent_count |
| --- | --- |
| Managed | 27 |
| Unmanaged | 2896 |

<details><summary>SQL</summary>

`sql
SELECT CASE WHEN is_managed THEN 'Managed' ELSE 'Unmanaged' END AS env_mgmt,
                   COUNT(DISTINCT agent_key) AS agent_count
            FROM automation_d.silver.vw_agent_governance
            WHERE is_valid_agent
            GROUP BY is_managed
            ORDER BY env_mgmt
`
`
</details>

## Agents by Environment Type

Dataset: ds_add_adoption_env_type

Rows returned: **3**

| environment_type | agent_count |
| --- | --- |
| Default | 1573 |
| Production | 209 |
| Developer | 6 |

<details><summary>SQL</summary>

`sql
SELECT environment_type, COUNT(DISTINCT agent_key) AS agent_count
            FROM automation_d.silver.vw_agent_governance
            WHERE is_valid_agent AND environment_type IS NOT NULL
            GROUP BY environment_type
            ORDER BY agent_count DESC
`
`
</details>

## Agents by Environment Region

Dataset: ds_add_adoption_env_region

Rows returned: **2**

| environment_region | agent_count |
| --- | --- |
| europe | 1788 |
|  | 1135 |

<details><summary>SQL</summary>

`sql
SELECT environment_region, COUNT(DISTINCT agent_key) AS agent_count
            FROM automation_d.silver.vw_agent_governance
            WHERE is_valid_agent
            GROUP BY environment_region
            ORDER BY agent_count DESC
`
`
</details>

