# Executive Summary

Captured: **2026-11-07 07:24 UTC**

Default filters only (no cross-filter selections).

## Introduction KPIs

Dataset: ds_intro_kpis

Rows returned: **1**

| total_agents | total_makers | created_last_30d | prepaid_credits | prepaid_cost_eur | payg_credits | payg_cost_eur |
| --- | --- | --- | --- | --- | --- | --- |
| 2923 | 717 | 481 | 469594.0 | 3255.23 | 330469 | 2290.81 |

### Values

- **total_agents**: 2923
- **total_makers**: 717
- **created_last_30d**: 481
- **prepaid_credits**: 469594.0
- **prepaid_cost_eur**: 3255.23
- **payg_credits**: 330469
- **payg_cost_eur**: 2290.81

<details><summary>SQL</summary>

`sql
SELECT
              g.total_agents,
              g.total_makers,
              d.created_last_30d,
              c.prepaid_credits,
              c.prepaid_cost_eur,
              e.payg_credits,
              e.payg_cost_eur
            FROM (
              SELECT
                MEASURE(valid_agent_count) AS total_agents,
                MEASURE(maker_count) AS total_makers
              FROM automation_d.silver.metric_agent_governance
            ) g
            CROSS JOIN (
              SELECT COUNT(DISTINCT g2.agent_key) AS created_last_30d
              FROM automation_d.silver.vw_agent_governance g2
              LEFT JOIN (SELECT Item_ID, MAX(Created_on) AS Created_on FROM automation_d.silver.agents_inventory GROUP BY Item_ID) ai2 ON g2.agent_id = ai2.Item_ID
              WHERE g2.is_valid_agent
                AND COALESCE(g2.created_on_date, DATE(TRY_TO_TIMESTAMP(ai2.Created_on, 'MM/dd/yy')), DATE(TRY_TO_TIMESTAMP(ai2.Created_on, 'dd/MM/yy')), DATE(TRY_TO_TIMESTAMP(ai2.Created_on, 'yyyy-MM-dd')), DATE(TRY_TO_TIMESTAMP(ai2.Created_on, 'MM/dd/yyyy')), DATE(TRY_TO_TIMESTAMP(ai2.Created_on, 'dd/MM/yyyy'))) > current_date() - 30
                AND COALESCE(g2.created_on_date, DATE(TRY_TO_TIMESTAMP(ai2.Created_on, 'MM/dd/yy')), DATE(TRY_TO_TIMESTAMP(ai2.Created_on, 'dd/MM/yy')), DATE(TRY_TO_TIMESTAMP(ai2.Created_on, 'yyyy-MM-dd')), DATE(TRY_TO_TIMESTAMP(ai2.Created_on, 'MM/dd/yyyy')), DATE(TRY_TO_TIMESTAMP(ai2.Created_on, 'dd/MM/yyyy'))) <= current_date()
            ) d
            CROSS JOIN (
              SELECT
                MEASURE(total_consumption_credits) AS prepaid_credits,
                ROUND(MEASURE(total_consumption_cost_eur), 2) AS prepaid_cost_eur
              FROM automation_d.silver.metric_credit_consumption
            ) c
            CROSS JOIN (
              SELECT
                MEASURE(pay_as_you_go_credits) AS payg_credits,
                ROUND(MEASURE(pay_as_you_go_credits) * (SELECT MAX(credit_to_eur) FROM automation_d.silver.ref_credit_rate), 2) AS payg_cost_eur
              FROM automation_d.silver.metric_environment_consumption
            ) e
`
`
</details>

## Top 10 Agents by Credit

Dataset: ds_top10_agents

Rows returned: **557**; showing first 25

| agent_name | agent_category | country | business_function | job_family | user_email | credits | cost_eur |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Order to cash agent LDE | Copilot Studio | POL | Corporate Manufacturing | Supply Chain (JF_09) | wojciech.soltysik@etexgroup.com | 7.0 | 0.048524 |
| Logistics agent LDE | Copilot Studio | POL | Corporate Manufacturing | Supply Chain (JF_09) | wojciech.soltysik@etexgroup.com | 16.0 | 0.110912 |
| Polaris Insulation Agent | Copilot Studio | GBR | Insulation | Sales (JF_13) | amy.meiklejohn@etexgroup.com | 17.0 | 0.11784399999999999 |
| ADONIA ADOs Navigation Insight assistant | Copilot Studio | Unmapped | Unmapped | Unmapped | rupesh.aragonda@etexgroup.com | 6.0 | 0.041592 |
| CopilotStudio_AppStudio | Copilot Studio | Unmapped | Unmapped | Unmapped | rupesh.aragonda@etexgroup.com | 59.5 | 0.412454 |
| Polaris Insulation Agent | Copilot Studio | ESP | Corporate Finance | Finance (JF_03) | elena.gonzalez@etexgroup.com | 18.0 | 0.124776 |
| Polaris Insulation Agent | Copilot Studio | POL | Insulation | Sales (JF_13) | zuzanna.mieczkowska@etexgroup.com | 168.0 | 1.164576 |
| Polaris Insulation Agent | Copilot Studio | ESP | Insulation | Administration (JF_01) | meredith.slevin@etexgroup.com | 62.0 | 0.429784 |
| Assistant 1 | Copilot Studio | Unmapped | Unmapped | Unmapped | mohamed.neghmache@eteximc.com | 31.6 | 0.2190512 |
| embedded EWM Assistant SKamol  | Copilot Studio | BEL | Etex IT | Information Technology (JF_07) | matthias.goeminne@etexgroup.com | 4.0 | 0.027728 |
| ITSM: Ticket Quality Analyzer | Copilot Studio | LTU | Etex IT | Information Technology (JF_07) | donatas.bulota@etexgroup.com | 729.2 | 5.054814400000001 |
| Polaris Insulation Agent | Copilot Studio | FRA | Insulation | Supply Chain (JF_09) | leopoldine.planchon@etexgroup.com | 2.0 | 0.013864 |
| embedded EWM Assistant SKamol  | Copilot Studio | DNK | Corporate Manufacturing | Supply Chain (JF_09) | henrik.kristiansen@etexgroup.com | 10.0 | 0.06931999999999999 |
| Stibo AGENT | Copilot Studio | MYS | Etex Industry & Promat Platform | Marketing (JF_10) | kin.lim@etexgroup.com | 7.0 | 0.048524 |
| FC Agent - PoC | Copilot Studio | NGA | Corporate Manufacturing | Project Management (JF_19) | nathaniel.edeoghon@etexgroup.com | 24.0 | 0.166368 |
| Agent Bob | Copilot Studio | BEL | Corporate Finance | Finance (JF_03) | gaukhar.sarsymbayeva@etexgroup.com | 86.0 | 0.596152 |
| Stibo AGENT | Copilot Studio | GBR | Corporate Manufacturing | Supply Chain (JF_09) | tracey.green@etexgroup.com | 3.0 | 0.020796 |
| Polaris Insulation Agent | Copilot Studio | DEU | Corporate Manufacturing | Manufacturing (JF_15) | sebastian.missalle@etexgroup.com | 4.0 | 0.027728 |
| Stibo AGENT | Copilot Studio | AUS | Etex Building Performance | Marketing (JF_10) | damian.hoyle@etexgroup.com | 2.0 | 0.013864 |
| ADA 1.0 | Copilot Studio | Unmapped | Unmapped | Unmapped | sam.corbeel@etexgroup.com | 181.8 | 1.2602376 |
| Polaris Insulation Agent | Copilot Studio | DEU | Corporate Finance | Finance (JF_03) | adam.nowak@etexgroup.com | 68.0 | 0.47137599999999996 |
| Polaris Insulation Agent | Copilot Studio | POL | Corporate Manufacturing | Supply Chain (JF_09) | dawid.swatek@etexgroup.com | 60.0 | 0.41592 |
| Etex DDMRP assistant | Copilot Studio | LUX | Corporate Manufacturing | Supply Chain (JF_09) | timothee.dor@etexgroup.com | 18.0 | 0.124776 |
| Logistics agent LDE | Copilot Studio | ARG | Etex Building Performance | Supply Chain (JF_09) | micaela.quiroga@etexgroup.com | 2.0 | 0.013864 |
| Polaris Insulation Agent | Copilot Studio | BEL | Etex IT | Information Technology (JF_07) | dirk.van.dijck@etexgroup.com | 2.0 | 0.013864 |

<details><summary>SQL</summary>

`sql
SELECT agent_name, agent_category, country, business_function, job_family, user_email,
                   MEASURE(total_consumption_credits) AS credits,
                   MEASURE(total_consumption_cost_eur) AS cost_eur
            FROM automation_d.silver.metric_credit_consumption
            WHERE agent_category <> 'Platform Tool'
            GROUP BY agent_name, agent_category, country, business_function, job_family, user_email
`
`
</details>

## Credit Consumption by Bucket

Dataset: ds_credit_split

Rows returned: **1170**; showing first 25

| agent_category | sort_order | country | business_function | job_family | user_email | credits | cost_eur |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Copilot Studio | 1 | FRA | Corporate Manufacturing | Engineering (JF_23) | erwan.mell@etexgroup.com | 774.4 | 5.3681408 |
| Agent Builder | 2 | SVN | Corporate Manufacturing | Manufacturing (JF_15) | ingrid.sikosek@etexgroup.com | 0.0 | 0.0 |
| Platform Tool | 3 | BEL | Corporate Manufacturing | Manufacturing (JF_15) | stefan.leblanc@etexgroup.com | 0.0 | 0.0 |
| Copilot Studio | 1 | DEU | Insulation | Customer Service (JF_17) | doreen.marohn@etexgroup.com | 31.0 | 0.214892 |
| Agent Builder | 2 | BEL | Etex IT | Information Technology (JF_07) | hans.bogaert@etexgroup.com | 0.0 | 0.0 |
| Platform Tool | 3 | DEU | Corporate Finance | Finance (JF_03) | adam.nowak@etexgroup.com | 0.0 | 0.0 |
| Copilot Studio | 1 | DNK | Corporate Manufacturing | Manufacturing (JF_15) | rune.tan@etexgroup.com | 104.0 | 0.720928 |
| Agent Builder | 2 | HUN | Insulation | Marketing (JF_10) | melinda.erdei@etexgroup.com | 0.0 | 0.0 |
| Platform Tool | 3 | BEL | Corporate Manufacturing | Engineering (JF_23) | joren.bijdekerke@etexgroup.com | 0.0 | 0.0 |
| Copilot Studio | 1 | CHN | Corporate HR | Human Resources & Organisation (JF_06) | yingyun.yang@etexgroup.com | 16.0 | 0.110912 |
| Agent Builder | 2 | BEL | Etex IT | Information Technology (JF_07) | nicolas.schoovaerts@etexgroup.com | 0.0 | 0.0 |
| Platform Tool | 3 | IRL | Corporate Manufacturing | Customer Service (JF_17) | sandra.lynch@etexgroup.com | 0.0 | 0.0 |
| Copilot Studio | 1 | ESP | Insulation | Marketing (JF_10) | marina.alonso@etexgroup.com | 1.0 | 0.006932 |
| Agent Builder | 2 | BEL | Corporate Manufacturing | Administration (JF_01) | ruby.bruylant@etexgroup.com | 0.0 | 0.0 |
| Platform Tool | 3 | BEL | Corporate Manufacturing | Supply Chain (JF_09) | gert-jan.coucke@etexgroup.com | 0.0 | 0.0 |
| Copilot Studio | 1 | DEU | Corporate Manufacturing | Manufacturing (JF_15) | lutz.mueller@etexgroup.com | 71.0 | 0.492172 |
| Agent Builder | 2 | GBR | Corporate HR | Human Resources & Organisation (JF_06) | izabela.phungtuan@etexgroup.com | 0.0 | 0.0 |
| Platform Tool | 3 | DEU | Insulation | Marketing (JF_10) | sergei.rozenko@etexgroup.com | 0.0 | 0.0 |
| Copilot Studio | 1 | GBR | Insulation | Customer Service (JF_17) | gemma.mundell@etexgroup.com | 2.0 | 0.013864 |
| Agent Builder | 2 | Unmapped | Unmapped | Unmapped | victor.diazjimenez.leaver@etexgroup.com | 0.0 | 0.0 |
| Platform Tool | 3 | FRA | Insulation | General Management (JF_04) | adovi.adote@etexgroup.com | 0.0 | 0.0 |
| Copilot Studio | 1 | FRA | Insulation | Customer Service (JF_17) | christine.fourmand@etexgroup.com | 16.0 | 0.110912 |
| Agent Builder | 2 | BEL | Insulation | Sales (JF_13) | kim.joos@etexgroup.com | 0.0 | 0.0 |
| Platform Tool | 3 | DEU | Corporate Manufacturing | Manufacturing (JF_15) | tristan.schramm@etexgroup.com | 0.0 | 0.0 |
| Copilot Studio | 1 | ESP | Corporate Finance | Finance (JF_03) | annabel.quesada-esteve@etexgroup.com | 70.0 | 0.48524 |

<details><summary>SQL</summary>

`sql
WITH c AS (
              SELECT agent_category, country, business_function, job_family, user_email,
                     MEASURE(total_consumption_credits) AS credits,
                     MEASURE(total_consumption_cost_eur) AS cost_eur
              FROM automation_d.silver.metric_credit_consumption
              GROUP BY agent_category, country, business_function, job_family, user_email
            ),
            k AS (SELECT DISTINCT country, business_function, job_family, user_email FROM c),
            b AS (
              SELECT 'Copilot Studio' AS agent_category, 1 AS sort_order
              UNION ALL SELECT 'Agent Builder', 2
              UNION ALL SELECT 'Platform Tool', 3
            )
            SELECT b.agent_category, b.sort_order,
                   k.country, k.business_function, k.job_family, k.user_email,
                   COALESCE(c.credits, 0) AS credits,
                   COALESCE(c.cost_eur, 0) AS cost_eur
            FROM b
            CROSS JOIN k
            LEFT JOIN c
              ON  c.agent_category = b.agent_category
              AND c.country <=> k.country
              AND c.business_function <=> k.business_function
              AND c.job_family <=> k.job_family
              AND c.user_email <=> k.user_email
`
`
</details>

## Cost Headline KPIs

Dataset: ds_add_cost_headline

Rows returned: **390**; showing first 25

| country | business_function | job_family | user_email | total_credits | total_cost_eur |
| --- | --- | --- | --- | --- | --- |
| POL | Corporate Manufacturing | Supply Chain (JF_09) | wojciech.soltysik@etexgroup.com | 23.0 | 0.159436 |
| GBR | Insulation | Sales (JF_13) | amy.meiklejohn@etexgroup.com | 17.0 | 0.11784399999999999 |
| Unmapped | Unmapped | Unmapped | rupesh.aragonda@etexgroup.com | 65.5 | 0.454046 |
| ESP | Corporate Finance | Finance (JF_03) | elena.gonzalez@etexgroup.com | 18.0 | 0.124776 |
| POL | Insulation | Sales (JF_13) | zuzanna.mieczkowska@etexgroup.com | 168.0 | 1.164576 |
| ESP | Insulation | Administration (JF_01) | meredith.slevin@etexgroup.com | 62.0 | 0.429784 |
| Unmapped | Unmapped | Unmapped | mohamed.neghmache@eteximc.com | 31.6 | 0.2190512 |
| BEL | Etex IT | Information Technology (JF_07) | matthias.goeminne@etexgroup.com | 4.0 | 0.027728 |
| LTU | Etex IT | Information Technology (JF_07) | donatas.bulota@etexgroup.com | 729.2 | 5.054814400000001 |
| FRA | Insulation | Supply Chain (JF_09) | leopoldine.planchon@etexgroup.com | 2.0 | 0.013864 |
| DNK | Corporate Manufacturing | Supply Chain (JF_09) | henrik.kristiansen@etexgroup.com | 10.0 | 0.06931999999999999 |
| MYS | Etex Industry & Promat Platform | Marketing (JF_10) | kin.lim@etexgroup.com | 7.0 | 0.048524 |
| NGA | Corporate Manufacturing | Project Management (JF_19) | nathaniel.edeoghon@etexgroup.com | 24.0 | 0.166368 |
| BEL | Corporate Finance | Finance (JF_03) | gaukhar.sarsymbayeva@etexgroup.com | 86.0 | 0.596152 |
| GBR | Corporate Manufacturing | Supply Chain (JF_09) | tracey.green@etexgroup.com | 3.0 | 0.020796 |
| DEU | Corporate Manufacturing | Manufacturing (JF_15) | sebastian.missalle@etexgroup.com | 4.0 | 0.027728 |
| AUS | Etex Building Performance | Marketing (JF_10) | damian.hoyle@etexgroup.com | 2.0 | 0.013864 |
| Unmapped | Unmapped | Unmapped | sam.corbeel@etexgroup.com | 181.8 | 1.2602376 |
| DEU | Corporate Finance | Finance (JF_03) | adam.nowak@etexgroup.com | 68.0 | 0.47137599999999996 |
| POL | Corporate Manufacturing | Supply Chain (JF_09) | dawid.swatek@etexgroup.com | 60.0 | 0.41592 |
| LUX | Corporate Manufacturing | Supply Chain (JF_09) | timothee.dor@etexgroup.com | 18.0 | 0.124776 |
| ARG | Etex Building Performance | Supply Chain (JF_09) | micaela.quiroga@etexgroup.com | 2.0 | 0.013864 |
| BEL | Etex IT | Information Technology (JF_07) | dirk.van.dijck@etexgroup.com | 2.0 | 0.013864 |
| AUS | Etex Building Performance | Marketing (JF_10) | allyshia.tran@etexgroup.com | 4.0 | 0.027728 |
| DEU | Corporate HR | Human Resources & Organisation (JF_06) | saskia.petzold@etexgroup.com | 18.0 | 0.12477599999999998 |

<details><summary>SQL</summary>

`sql
SELECT country, business_function, job_family, user_email,
                   MEASURE(total_consumption_credits) AS total_credits,
                   MEASURE(total_consumption_cost_eur) AS total_cost_eur
            FROM automation_d.silver.metric_credit_consumption
            GROUP BY country, business_function, job_family, user_email
`
`
</details>

## Projected Monthly Run-rate

Dataset: ds_add_cost_runrate

Rows returned: **1**

| avg_daily_credits | projected_monthly_credits | projected_monthly_eur |
| --- | --- | --- |
| 1486.5 | 44595.0 | 309.13 |

### Values

- **avg_daily_credits**: 1486.5
- **projected_monthly_credits**: 44595.0
- **projected_monthly_eur**: 309.13

<details><summary>SQL</summary>

`sql
SELECT
              ROUND(SUM(prepaid_consumed_quantity) / COUNT(DISTINCT usage_date), 1) AS avg_daily_credits,
              ROUND(SUM(prepaid_consumed_quantity) / COUNT(DISTINCT usage_date) * 30, 0) AS projected_monthly_credits,
              ROUND(SUM(prepaid_consumed_quantity) / COUNT(DISTINCT usage_date) * 30 * (SELECT MAX(credit_to_eur) FROM automation_d.silver.ref_credit_rate), 2) AS projected_monthly_eur
            FROM automation_d.silver.fact_environment_credit
`
`
</details>

## Credit by Product

Dataset: ds_add_cost_product

Rows returned: **2**

| product | credits | cost_eur |
| --- | --- | --- |
| Copilot Studio | 471512.4 | 3268.52 |
| Dataverse | 1.6 | 0.01 |

<details><summary>SQL</summary>

`sql
SELECT product,
                   ROUND(MEASURE(total_credits), 1) AS credits,
                   ROUND(MEASURE(total_cost_eur), 2) AS cost_eur
            FROM automation_d.silver.metric_agent_feature_credit
            GROUP BY product
            ORDER BY credits DESC
`
`
</details>

## Billed vs Absorbed Credits

Dataset: ds_add_cost_billed_absorbed

Rows returned: **2**

| category | credits | cost_eur |
| --- | --- | --- |
| Billed (prepaid pool) | 466056.0 | 3230.7 |
| Absorbed (license/included) | 5458.0 | 37.83 |

<details><summary>SQL</summary>

`sql
SELECT 'Billed (prepaid pool)' AS category,
                   MEASURE(billed_credits) AS credits,
                   ROUND(MEASURE(billed_credits) * (SELECT MAX(credit_to_eur) FROM automation_d.silver.ref_credit_rate), 2) AS cost_eur
            FROM automation_d.silver.metric_agent_feature_credit
            UNION ALL
            SELECT 'Absorbed (license/included)',
                   ROUND(MEASURE(non_billed_credits), 1),
                   ROUND(MEASURE(non_billed_credits) * (SELECT MAX(credit_to_eur) FROM automation_d.silver.ref_credit_rate), 2)
            FROM automation_d.silver.metric_agent_feature_credit
`
`
</details>

## Consumption by License Status

Dataset: ds_add_cost_by_license

Rows returned: **2**

| license_status | users | credits | cost_eur |
| --- | --- | --- | --- |
| M365 Copilot licensed | 124 | 316255.4 | 2192.28 |
| Not licensed | 266 | 153338.6 | 1062.94 |

<details><summary>SQL</summary>

`sql
SELECT CASE WHEN LOWER(m365_copilot_licensed) IN ('true', 'yes', '1') THEN 'M365 Copilot licensed' ELSE 'Not licensed' END AS license_status,
                   COUNT(DISTINCT user_email) AS users,
                   ROUND(MEASURE(total_consumption_credits), 1) AS credits,
                   ROUND(MEASURE(total_consumption_cost_eur), 2) AS cost_eur
            FROM automation_d.silver.metric_credit_consumption
            GROUP BY m365_copilot_licensed
            ORDER BY license_status
`
`
</details>

## Daily Prepaid Burn-down

Dataset: ds_add_cost_burndown

Rows returned: **28**; showing first 25

| date_eu | date | daily_credits | daily_cost_eur |
| --- | --- | --- | --- |
| 08/10/2026 | 2026-10-08 | 121 | 0.84 |
| 09/10/2026 | 2026-10-09 | 838 | 5.81 |
| 11/10/2026 | 2026-10-11 | 0 | 0.0 |
| 12/10/2026 | 2026-10-12 | 59 | 0.41 |
| 13/10/2026 | 2026-10-13 | 18764 | 130.07 |
| 14/10/2026 | 2026-10-14 | 1102 | 7.64 |
| 15/10/2026 | 2026-10-15 | 993 | 6.88 |
| 16/10/2026 | 2026-10-16 | 6786 | 47.04 |
| 17/10/2026 | 2026-10-17 | 6239 | 43.25 |
| 18/10/2026 | 2026-10-18 | 0 | 0.0 |
| 19/10/2026 | 2026-10-19 | 0 | 0.0 |
| 20/10/2026 | 2026-10-20 | 2 | 0.01 |
| 21/10/2026 | 2026-10-21 | 0 | 0.0 |
| 22/10/2026 | 2026-10-22 | 0 | 0.0 |
| 23/10/2026 | 2026-10-23 | 0 | 0.0 |
| 24/10/2026 | 2026-10-24 | 0 | 0.0 |
| 25/10/2026 | 2026-10-25 | 0 | 0.0 |
| 26/10/2026 | 2026-10-26 | 256 | 1.77 |
| 27/10/2026 | 2026-10-27 | 1267 | 8.78 |
| 28/10/2026 | 2026-10-28 | 140 | 0.97 |
| 29/10/2026 | 2026-10-29 | 401 | 2.78 |
| 30/10/2026 | 2026-10-30 | 168 | 1.16 |
| 31/10/2026 | 2026-10-31 | 0 | 0.0 |
| 01/11/2026 | 2026-11-01 | 1 | 0.01 |
| 02/11/2026 | 2026-11-02 | 0 | 0.0 |

<details><summary>SQL</summary>

`sql
SELECT usage_date_eu AS date_eu,
                   usage_date AS date,
                   SUM(prepaid_consumed_quantity) AS daily_credits,
                   ROUND(SUM(prepaid_consumed_quantity) * (SELECT MAX(credit_to_eur) FROM automation_d.silver.ref_credit_rate), 2) AS daily_cost_eur
            FROM automation_d.silver.fact_environment_credit
            GROUP BY usage_date_eu, usage_date
            ORDER BY usage_date
`
`
</details>

