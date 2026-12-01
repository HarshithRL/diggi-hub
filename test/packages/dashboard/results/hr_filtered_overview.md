# HR Filtered · Overview

Captured: **2026-11-07 07:24 UTC**

Default filters only (no cross-filter selections).

## HR Filter · Headline KPIs

Dataset: ds_hr_headline

Rows returned: **390**; showing first 25

| country | business_function | job_family | user_email | total_credits | total_cost_eur | active_users | agents_used |
| --- | --- | --- | --- | --- | --- | --- | --- |
| POL | Corporate Manufacturing | Supply Chain (JF_09) | wojciech.soltysik@etexgroup.com | 23.0 | 0.159436 | 1 | 2 |
| GBR | Insulation | Sales (JF_13) | amy.meiklejohn@etexgroup.com | 17.0 | 0.11784399999999999 | 1 | 1 |
| Unmapped | Unmapped | Unmapped | rupesh.aragonda@etexgroup.com | 65.5 | 0.454046 | 1 | 2 |
| ESP | Corporate Finance | Finance (JF_03) | elena.gonzalez@etexgroup.com | 18.0 | 0.124776 | 1 | 1 |
| POL | Insulation | Sales (JF_13) | zuzanna.mieczkowska@etexgroup.com | 168.0 | 1.164576 | 1 | 1 |
| ESP | Insulation | Administration (JF_01) | meredith.slevin@etexgroup.com | 62.0 | 0.429784 | 1 | 1 |
| Unmapped | Unmapped | Unmapped | mohamed.neghmache@eteximc.com | 31.6 | 0.2190512 | 1 | 1 |
| BEL | Etex IT | Information Technology (JF_07) | matthias.goeminne@etexgroup.com | 4.0 | 0.027728 | 1 | 1 |
| LTU | Etex IT | Information Technology (JF_07) | donatas.bulota@etexgroup.com | 729.2 | 5.054814400000001 | 1 | 1 |
| FRA | Insulation | Supply Chain (JF_09) | leopoldine.planchon@etexgroup.com | 2.0 | 0.013864 | 1 | 1 |
| DNK | Corporate Manufacturing | Supply Chain (JF_09) | henrik.kristiansen@etexgroup.com | 10.0 | 0.06931999999999999 | 1 | 1 |
| MYS | Etex Industry & Promat Platform | Marketing (JF_10) | kin.lim@etexgroup.com | 7.0 | 0.048524 | 1 | 1 |
| NGA | Corporate Manufacturing | Project Management (JF_19) | nathaniel.edeoghon@etexgroup.com | 24.0 | 0.166368 | 1 | 1 |
| BEL | Corporate Finance | Finance (JF_03) | gaukhar.sarsymbayeva@etexgroup.com | 86.0 | 0.596152 | 1 | 1 |
| GBR | Corporate Manufacturing | Supply Chain (JF_09) | tracey.green@etexgroup.com | 3.0 | 0.020796 | 1 | 1 |
| DEU | Corporate Manufacturing | Manufacturing (JF_15) | sebastian.missalle@etexgroup.com | 4.0 | 0.027728 | 1 | 1 |
| AUS | Etex Building Performance | Marketing (JF_10) | damian.hoyle@etexgroup.com | 2.0 | 0.013864 | 1 | 1 |
| Unmapped | Unmapped | Unmapped | sam.corbeel@etexgroup.com | 181.8 | 1.2602376 | 1 | 1 |
| DEU | Corporate Finance | Finance (JF_03) | adam.nowak@etexgroup.com | 68.0 | 0.47137599999999996 | 1 | 1 |
| POL | Corporate Manufacturing | Supply Chain (JF_09) | dawid.swatek@etexgroup.com | 60.0 | 0.41592 | 1 | 1 |
| LUX | Corporate Manufacturing | Supply Chain (JF_09) | timothee.dor@etexgroup.com | 18.0 | 0.124776 | 1 | 1 |
| ARG | Etex Building Performance | Supply Chain (JF_09) | micaela.quiroga@etexgroup.com | 2.0 | 0.013864 | 1 | 1 |
| BEL | Etex IT | Information Technology (JF_07) | dirk.van.dijck@etexgroup.com | 2.0 | 0.013864 | 1 | 1 |
| AUS | Etex Building Performance | Marketing (JF_10) | allyshia.tran@etexgroup.com | 4.0 | 0.027728 | 1 | 1 |
| DEU | Corporate HR | Human Resources & Organisation (JF_06) | saskia.petzold@etexgroup.com | 18.0 | 0.12477599999999998 | 1 | 2 |

<details><summary>SQL</summary>

`sql
SELECT country, business_function, job_family, user_email,
                   MEASURE(total_consumption_credits) AS total_credits,
                   MEASURE(total_consumption_cost_eur) AS total_cost_eur,
                   MEASURE(active_users) AS active_users,
                   MEASURE(agents_used) AS agents_used
            FROM automation_d.silver.metric_credit_consumption
            GROUP BY country, business_function, job_family, user_email
`
`
</details>

## HR Filter · Credits by Country

Dataset: ds_hr_by_country

Rows returned: **390**; showing first 25

| country | business_function | job_family | user_email | credits | cost_eur |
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
                   MEASURE(total_consumption_credits) AS credits,
                   MEASURE(total_consumption_cost_eur) AS cost_eur
            FROM automation_d.silver.metric_credit_consumption
            GROUP BY country, business_function, job_family, user_email
`
`
</details>

## HR Filter · Credits by Function

Dataset: ds_hr_by_function

Rows returned: **390**; showing first 25

| business_function | country | job_family | user_email | credits | cost_eur |
| --- | --- | --- | --- | --- | --- |
| Corporate Manufacturing | POL | Supply Chain (JF_09) | wojciech.soltysik@etexgroup.com | 23.0 | 0.159436 |
| Insulation | GBR | Sales (JF_13) | amy.meiklejohn@etexgroup.com | 17.0 | 0.11784399999999999 |
| Unmapped | Unmapped | Unmapped | rupesh.aragonda@etexgroup.com | 65.5 | 0.454046 |
| Corporate Finance | ESP | Finance (JF_03) | elena.gonzalez@etexgroup.com | 18.0 | 0.124776 |
| Insulation | POL | Sales (JF_13) | zuzanna.mieczkowska@etexgroup.com | 168.0 | 1.164576 |
| Insulation | ESP | Administration (JF_01) | meredith.slevin@etexgroup.com | 62.0 | 0.429784 |
| Unmapped | Unmapped | Unmapped | mohamed.neghmache@eteximc.com | 31.6 | 0.2190512 |
| Etex IT | BEL | Information Technology (JF_07) | matthias.goeminne@etexgroup.com | 4.0 | 0.027728 |
| Etex IT | LTU | Information Technology (JF_07) | donatas.bulota@etexgroup.com | 729.2 | 5.054814400000001 |
| Insulation | FRA | Supply Chain (JF_09) | leopoldine.planchon@etexgroup.com | 2.0 | 0.013864 |
| Corporate Manufacturing | DNK | Supply Chain (JF_09) | henrik.kristiansen@etexgroup.com | 10.0 | 0.06931999999999999 |
| Etex Industry & Promat Platform | MYS | Marketing (JF_10) | kin.lim@etexgroup.com | 7.0 | 0.048524 |
| Corporate Manufacturing | NGA | Project Management (JF_19) | nathaniel.edeoghon@etexgroup.com | 24.0 | 0.166368 |
| Corporate Finance | BEL | Finance (JF_03) | gaukhar.sarsymbayeva@etexgroup.com | 86.0 | 0.596152 |
| Corporate Manufacturing | GBR | Supply Chain (JF_09) | tracey.green@etexgroup.com | 3.0 | 0.020796 |
| Corporate Manufacturing | DEU | Manufacturing (JF_15) | sebastian.missalle@etexgroup.com | 4.0 | 0.027728 |
| Etex Building Performance | AUS | Marketing (JF_10) | damian.hoyle@etexgroup.com | 2.0 | 0.013864 |
| Unmapped | Unmapped | Unmapped | sam.corbeel@etexgroup.com | 181.8 | 1.2602376 |
| Corporate Finance | DEU | Finance (JF_03) | adam.nowak@etexgroup.com | 68.0 | 0.47137599999999996 |
| Corporate Manufacturing | POL | Supply Chain (JF_09) | dawid.swatek@etexgroup.com | 60.0 | 0.41592 |
| Corporate Manufacturing | LUX | Supply Chain (JF_09) | timothee.dor@etexgroup.com | 18.0 | 0.124776 |
| Etex Building Performance | ARG | Supply Chain (JF_09) | micaela.quiroga@etexgroup.com | 2.0 | 0.013864 |
| Etex IT | BEL | Information Technology (JF_07) | dirk.van.dijck@etexgroup.com | 2.0 | 0.013864 |
| Etex Building Performance | AUS | Marketing (JF_10) | allyshia.tran@etexgroup.com | 4.0 | 0.027728 |
| Corporate HR | DEU | Human Resources & Organisation (JF_06) | saskia.petzold@etexgroup.com | 18.0 | 0.12477599999999998 |

<details><summary>SQL</summary>

`sql
SELECT business_function, country, job_family, user_email,
                   MEASURE(total_consumption_credits) AS credits,
                   MEASURE(total_consumption_cost_eur) AS cost_eur
            FROM automation_d.silver.metric_credit_consumption
            GROUP BY business_function, country, job_family, user_email
`
`
</details>

## HR Filter · Credits by Agent Category

Dataset: ds_hr_by_category

Rows returned: **394**; showing first 25

| agent_category | country | business_function | job_family | user_email | credits | cost_eur |
| --- | --- | --- | --- | --- | --- | --- |
| Copilot Studio | POL | Corporate Manufacturing | Supply Chain (JF_09) | wojciech.soltysik@etexgroup.com | 23.0 | 0.159436 |
| Copilot Studio | GBR | Insulation | Sales (JF_13) | amy.meiklejohn@etexgroup.com | 17.0 | 0.11784399999999999 |
| Copilot Studio | Unmapped | Unmapped | Unmapped | rupesh.aragonda@etexgroup.com | 65.5 | 0.454046 |
| Copilot Studio | ESP | Corporate Finance | Finance (JF_03) | elena.gonzalez@etexgroup.com | 18.0 | 0.124776 |
| Copilot Studio | POL | Insulation | Sales (JF_13) | zuzanna.mieczkowska@etexgroup.com | 168.0 | 1.164576 |
| Copilot Studio | ESP | Insulation | Administration (JF_01) | meredith.slevin@etexgroup.com | 62.0 | 0.429784 |
| Copilot Studio | Unmapped | Unmapped | Unmapped | mohamed.neghmache@eteximc.com | 31.6 | 0.2190512 |
| Copilot Studio | BEL | Etex IT | Information Technology (JF_07) | matthias.goeminne@etexgroup.com | 4.0 | 0.027728 |
| Copilot Studio | LTU | Etex IT | Information Technology (JF_07) | donatas.bulota@etexgroup.com | 729.2 | 5.054814400000001 |
| Copilot Studio | FRA | Insulation | Supply Chain (JF_09) | leopoldine.planchon@etexgroup.com | 2.0 | 0.013864 |
| Copilot Studio | DNK | Corporate Manufacturing | Supply Chain (JF_09) | henrik.kristiansen@etexgroup.com | 10.0 | 0.06931999999999999 |
| Copilot Studio | MYS | Etex Industry & Promat Platform | Marketing (JF_10) | kin.lim@etexgroup.com | 7.0 | 0.048524 |
| Copilot Studio | NGA | Corporate Manufacturing | Project Management (JF_19) | nathaniel.edeoghon@etexgroup.com | 24.0 | 0.166368 |
| Copilot Studio | BEL | Corporate Finance | Finance (JF_03) | gaukhar.sarsymbayeva@etexgroup.com | 86.0 | 0.596152 |
| Copilot Studio | GBR | Corporate Manufacturing | Supply Chain (JF_09) | tracey.green@etexgroup.com | 3.0 | 0.020796 |
| Copilot Studio | DEU | Corporate Manufacturing | Manufacturing (JF_15) | sebastian.missalle@etexgroup.com | 4.0 | 0.027728 |
| Copilot Studio | AUS | Etex Building Performance | Marketing (JF_10) | damian.hoyle@etexgroup.com | 2.0 | 0.013864 |
| Copilot Studio | Unmapped | Unmapped | Unmapped | sam.corbeel@etexgroup.com | 181.8 | 1.2602376 |
| Copilot Studio | DEU | Corporate Finance | Finance (JF_03) | adam.nowak@etexgroup.com | 68.0 | 0.47137599999999996 |
| Copilot Studio | POL | Corporate Manufacturing | Supply Chain (JF_09) | dawid.swatek@etexgroup.com | 60.0 | 0.41592 |
| Copilot Studio | LUX | Corporate Manufacturing | Supply Chain (JF_09) | timothee.dor@etexgroup.com | 18.0 | 0.124776 |
| Copilot Studio | ARG | Etex Building Performance | Supply Chain (JF_09) | micaela.quiroga@etexgroup.com | 2.0 | 0.013864 |
| Copilot Studio | BEL | Etex IT | Information Technology (JF_07) | dirk.van.dijck@etexgroup.com | 2.0 | 0.013864 |
| Copilot Studio | AUS | Etex Building Performance | Marketing (JF_10) | allyshia.tran@etexgroup.com | 4.0 | 0.027728 |
| Copilot Studio | DEU | Corporate HR | Human Resources & Organisation (JF_06) | saskia.petzold@etexgroup.com | 18.0 | 0.12477599999999998 |

<details><summary>SQL</summary>

`sql
SELECT agent_category, country, business_function, job_family, user_email,
                   MEASURE(total_consumption_credits) AS credits,
                   MEASURE(total_consumption_cost_eur) AS cost_eur
            FROM automation_d.silver.metric_credit_consumption
            GROUP BY agent_category, country, business_function, job_family, user_email
`
`
</details>

