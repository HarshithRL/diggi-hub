# HR Filtered · Detail

Captured: **2026-11-07 07:24 UTC**

Default filters only (no cross-filter selections).

## HR Filter · Top Agents

Dataset: ds_hr_top_agents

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

## HR Filter · Top Users

Dataset: ds_hr_top_users

Rows returned: **390**; showing first 25

| user_email | country | business_function | job_family | credits | cost_eur |
| --- | --- | --- | --- | --- | --- |
| wojciech.soltysik@etexgroup.com | POL | Corporate Manufacturing | Supply Chain (JF_09) | 23.0 | 0.159436 |
| amy.meiklejohn@etexgroup.com | GBR | Insulation | Sales (JF_13) | 17.0 | 0.11784399999999999 |
| rupesh.aragonda@etexgroup.com | Unmapped | Unmapped | Unmapped | 65.5 | 0.454046 |
| elena.gonzalez@etexgroup.com | ESP | Corporate Finance | Finance (JF_03) | 18.0 | 0.124776 |
| zuzanna.mieczkowska@etexgroup.com | POL | Insulation | Sales (JF_13) | 168.0 | 1.164576 |
| meredith.slevin@etexgroup.com | ESP | Insulation | Administration (JF_01) | 62.0 | 0.429784 |
| mohamed.neghmache@eteximc.com | Unmapped | Unmapped | Unmapped | 31.6 | 0.2190512 |
| matthias.goeminne@etexgroup.com | BEL | Etex IT | Information Technology (JF_07) | 4.0 | 0.027728 |
| donatas.bulota@etexgroup.com | LTU | Etex IT | Information Technology (JF_07) | 729.2 | 5.054814400000001 |
| leopoldine.planchon@etexgroup.com | FRA | Insulation | Supply Chain (JF_09) | 2.0 | 0.013864 |
| henrik.kristiansen@etexgroup.com | DNK | Corporate Manufacturing | Supply Chain (JF_09) | 10.0 | 0.06931999999999999 |
| kin.lim@etexgroup.com | MYS | Etex Industry & Promat Platform | Marketing (JF_10) | 7.0 | 0.048524 |
| nathaniel.edeoghon@etexgroup.com | NGA | Corporate Manufacturing | Project Management (JF_19) | 24.0 | 0.166368 |
| gaukhar.sarsymbayeva@etexgroup.com | BEL | Corporate Finance | Finance (JF_03) | 86.0 | 0.596152 |
| tracey.green@etexgroup.com | GBR | Corporate Manufacturing | Supply Chain (JF_09) | 3.0 | 0.020796 |
| sebastian.missalle@etexgroup.com | DEU | Corporate Manufacturing | Manufacturing (JF_15) | 4.0 | 0.027728 |
| damian.hoyle@etexgroup.com | AUS | Etex Building Performance | Marketing (JF_10) | 2.0 | 0.013864 |
| sam.corbeel@etexgroup.com | Unmapped | Unmapped | Unmapped | 181.8 | 1.2602376 |
| adam.nowak@etexgroup.com | DEU | Corporate Finance | Finance (JF_03) | 68.0 | 0.47137599999999996 |
| dawid.swatek@etexgroup.com | POL | Corporate Manufacturing | Supply Chain (JF_09) | 60.0 | 0.41592 |
| timothee.dor@etexgroup.com | LUX | Corporate Manufacturing | Supply Chain (JF_09) | 18.0 | 0.124776 |
| micaela.quiroga@etexgroup.com | ARG | Etex Building Performance | Supply Chain (JF_09) | 2.0 | 0.013864 |
| dirk.van.dijck@etexgroup.com | BEL | Etex IT | Information Technology (JF_07) | 2.0 | 0.013864 |
| allyshia.tran@etexgroup.com | AUS | Etex Building Performance | Marketing (JF_10) | 4.0 | 0.027728 |
| saskia.petzold@etexgroup.com | DEU | Corporate HR | Human Resources & Organisation (JF_06) | 18.0 | 0.12477599999999998 |

<details><summary>SQL</summary>

`sql
SELECT user_email, country, business_function, job_family,
                   MEASURE(total_consumption_credits) AS credits,
                   MEASURE(total_consumption_cost_eur) AS cost_eur
            FROM automation_d.silver.metric_credit_consumption
            GROUP BY user_email, country, business_function, job_family
`
`
</details>

## HR Filter · Credits by Job Family

Dataset: ds_hr_by_job

Rows returned: **390**; showing first 25

| job_family | country | business_function | user_email | credits | cost_eur |
| --- | --- | --- | --- | --- | --- |
| Supply Chain (JF_09) | POL | Corporate Manufacturing | wojciech.soltysik@etexgroup.com | 23.0 | 0.159436 |
| Sales (JF_13) | GBR | Insulation | amy.meiklejohn@etexgroup.com | 17.0 | 0.11784399999999999 |
| Unmapped | Unmapped | Unmapped | rupesh.aragonda@etexgroup.com | 65.5 | 0.454046 |
| Finance (JF_03) | ESP | Corporate Finance | elena.gonzalez@etexgroup.com | 18.0 | 0.124776 |
| Sales (JF_13) | POL | Insulation | zuzanna.mieczkowska@etexgroup.com | 168.0 | 1.164576 |
| Administration (JF_01) | ESP | Insulation | meredith.slevin@etexgroup.com | 62.0 | 0.429784 |
| Unmapped | Unmapped | Unmapped | mohamed.neghmache@eteximc.com | 31.6 | 0.2190512 |
| Information Technology (JF_07) | BEL | Etex IT | matthias.goeminne@etexgroup.com | 4.0 | 0.027728 |
| Information Technology (JF_07) | LTU | Etex IT | donatas.bulota@etexgroup.com | 729.2 | 5.054814400000001 |
| Supply Chain (JF_09) | FRA | Insulation | leopoldine.planchon@etexgroup.com | 2.0 | 0.013864 |
| Supply Chain (JF_09) | DNK | Corporate Manufacturing | henrik.kristiansen@etexgroup.com | 10.0 | 0.06931999999999999 |
| Marketing (JF_10) | MYS | Etex Industry & Promat Platform | kin.lim@etexgroup.com | 7.0 | 0.048524 |
| Project Management (JF_19) | NGA | Corporate Manufacturing | nathaniel.edeoghon@etexgroup.com | 24.0 | 0.166368 |
| Finance (JF_03) | BEL | Corporate Finance | gaukhar.sarsymbayeva@etexgroup.com | 86.0 | 0.596152 |
| Supply Chain (JF_09) | GBR | Corporate Manufacturing | tracey.green@etexgroup.com | 3.0 | 0.020796 |
| Manufacturing (JF_15) | DEU | Corporate Manufacturing | sebastian.missalle@etexgroup.com | 4.0 | 0.027728 |
| Marketing (JF_10) | AUS | Etex Building Performance | damian.hoyle@etexgroup.com | 2.0 | 0.013864 |
| Unmapped | Unmapped | Unmapped | sam.corbeel@etexgroup.com | 181.8 | 1.2602376 |
| Finance (JF_03) | DEU | Corporate Finance | adam.nowak@etexgroup.com | 68.0 | 0.47137599999999996 |
| Supply Chain (JF_09) | POL | Corporate Manufacturing | dawid.swatek@etexgroup.com | 60.0 | 0.41592 |
| Supply Chain (JF_09) | LUX | Corporate Manufacturing | timothee.dor@etexgroup.com | 18.0 | 0.124776 |
| Supply Chain (JF_09) | ARG | Etex Building Performance | micaela.quiroga@etexgroup.com | 2.0 | 0.013864 |
| Information Technology (JF_07) | BEL | Etex IT | dirk.van.dijck@etexgroup.com | 2.0 | 0.013864 |
| Marketing (JF_10) | AUS | Etex Building Performance | allyshia.tran@etexgroup.com | 4.0 | 0.027728 |
| Human Resources & Organisation (JF_06) | DEU | Corporate HR | saskia.petzold@etexgroup.com | 18.0 | 0.12477599999999998 |

<details><summary>SQL</summary>

`sql
SELECT job_family, country, business_function, user_email,
                   MEASURE(total_consumption_credits) AS credits,
                   MEASURE(total_consumption_cost_eur) AS cost_eur
            FROM automation_d.silver.metric_credit_consumption
            GROUP BY job_family, country, business_function, user_email
`
`
</details>

## HR Filter · Credits by License

Dataset: ds_hr_by_license

Rows returned: **390**; showing first 25

| license_status | country | business_function | job_family | user_email | credits | cost_eur | users |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Not licensed | POL | Corporate Manufacturing | Supply Chain (JF_09) | wojciech.soltysik@etexgroup.com | 23.0 | 0.159436 | 1 |
| Not licensed | GBR | Insulation | Sales (JF_13) | amy.meiklejohn@etexgroup.com | 17.0 | 0.11784399999999999 | 1 |
| Not licensed | Unmapped | Unmapped | Unmapped | rupesh.aragonda@etexgroup.com | 65.5 | 0.454046 | 1 |
| M365 Copilot licensed | ESP | Corporate Finance | Finance (JF_03) | elena.gonzalez@etexgroup.com | 18.0 | 0.124776 | 1 |
| Not licensed | POL | Insulation | Sales (JF_13) | zuzanna.mieczkowska@etexgroup.com | 168.0 | 1.164576 | 1 |
| Not licensed | ESP | Insulation | Administration (JF_01) | meredith.slevin@etexgroup.com | 62.0 | 0.429784 | 1 |
| Not licensed | Unmapped | Unmapped | Unmapped | mohamed.neghmache@eteximc.com | 31.6 | 0.2190512 | 1 |
| M365 Copilot licensed | BEL | Etex IT | Information Technology (JF_07) | matthias.goeminne@etexgroup.com | 4.0 | 0.027728 | 1 |
| Not licensed | LTU | Etex IT | Information Technology (JF_07) | donatas.bulota@etexgroup.com | 729.2 | 5.054814400000001 | 1 |
| Not licensed | FRA | Insulation | Supply Chain (JF_09) | leopoldine.planchon@etexgroup.com | 2.0 | 0.013864 | 1 |
| Not licensed | DNK | Corporate Manufacturing | Supply Chain (JF_09) | henrik.kristiansen@etexgroup.com | 10.0 | 0.06931999999999999 | 1 |
| Not licensed | MYS | Etex Industry & Promat Platform | Marketing (JF_10) | kin.lim@etexgroup.com | 7.0 | 0.048524 | 1 |
| M365 Copilot licensed | NGA | Corporate Manufacturing | Project Management (JF_19) | nathaniel.edeoghon@etexgroup.com | 24.0 | 0.166368 | 1 |
| M365 Copilot licensed | BEL | Corporate Finance | Finance (JF_03) | gaukhar.sarsymbayeva@etexgroup.com | 86.0 | 0.596152 | 1 |
| Not licensed | GBR | Corporate Manufacturing | Supply Chain (JF_09) | tracey.green@etexgroup.com | 3.0 | 0.020796 | 1 |
| Not licensed | DEU | Corporate Manufacturing | Manufacturing (JF_15) | sebastian.missalle@etexgroup.com | 4.0 | 0.027728 | 1 |
| Not licensed | AUS | Etex Building Performance | Marketing (JF_10) | damian.hoyle@etexgroup.com | 2.0 | 0.013864 | 1 |
| Not licensed | Unmapped | Unmapped | Unmapped | sam.corbeel@etexgroup.com | 181.8 | 1.2602376 | 1 |
| M365 Copilot licensed | DEU | Corporate Finance | Finance (JF_03) | adam.nowak@etexgroup.com | 68.0 | 0.47137599999999996 | 1 |
| Not licensed | POL | Corporate Manufacturing | Supply Chain (JF_09) | dawid.swatek@etexgroup.com | 60.0 | 0.41592 | 1 |
| Not licensed | LUX | Corporate Manufacturing | Supply Chain (JF_09) | timothee.dor@etexgroup.com | 18.0 | 0.124776 | 1 |
| Not licensed | ARG | Etex Building Performance | Supply Chain (JF_09) | micaela.quiroga@etexgroup.com | 2.0 | 0.013864 | 1 |
| Not licensed | BEL | Etex IT | Information Technology (JF_07) | dirk.van.dijck@etexgroup.com | 2.0 | 0.013864 | 1 |
| Not licensed | AUS | Etex Building Performance | Marketing (JF_10) | allyshia.tran@etexgroup.com | 4.0 | 0.027728 | 1 |
| Not licensed | DEU | Corporate HR | Human Resources & Organisation (JF_06) | saskia.petzold@etexgroup.com | 18.0 | 0.12477599999999998 | 1 |

<details><summary>SQL</summary>

`sql
SELECT CASE WHEN LOWER(m365_copilot_licensed) IN ('true', 'yes', '1')
                        THEN 'M365 Copilot licensed' ELSE 'Not licensed' END AS license_status,
                   country, business_function, job_family, user_email,
                   MEASURE(total_consumption_credits) AS credits,
                   MEASURE(total_consumption_cost_eur) AS cost_eur,
                   MEASURE(active_users) AS users
            FROM automation_d.silver.metric_credit_consumption
            GROUP BY m365_copilot_licensed, country, business_function, job_family, user_email
`
`
</details>

