# Agent Builder Agents

Captured: **2026-11-07 07:24 UTC**

Default filters only (no cross-filter selections).

## Agent Builder Agents (base, agent grain)

Dataset: ds_builder_agents_base

Rows returned: **2364**; showing first 25

| agent_key | agent_name | created_by | environment_name | model | platform | status | orchestration | created_on_date | created_on_eu | is_no_auth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4801444805474684982 | Excel Expert Guide | Liesbeth De Schouwer | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-05-26 | 26/05/2026 | false |
| -1941812970188612661 | PPT preparation | Jirina Kustova | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-01-24 | 24/01/2026 | false |
| 16874156995980428 | New Agent | HILDRI  GUEVARA (External) | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2025-10-24 | 24/10/2025 | false |
| -4659947472869483820 | Plan My Day | Arash Pashaei Fam | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-06-05 | 05/06/2026 | false |
| 2772492984157932878 | Personal Leadership Coach | Arash Pashaei Fam | Microsoft 365 Copilot Agent Builder | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-09-06 | 06/09/2026 | false |
| -3544406285907922342 | Plan My Day | Leander Miele | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-08-13 | 13/08/2026 | false |
| -6656786759273626790 | Analista | Liesbeth De Schouwer | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2025-11-19 | 19/11/2025 | false |
| 4871213111337272225 | Customer Insights Assistant | Kim Siefert | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-07-27 | 27/07/2026 | false |
| -9093750826751496071 | Package Leader Assistant | Ajay Yellumahanthy | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-03-25 | 25/03/2026 | false |
| -2233503391259549906 | BAC Test email writer | HILDRI  GUEVARA (External) | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2025-12-16 | 16/12/2025 | false |
| -566068599013532315 | CaSi DMAIC helper | Kim Siefert | Microsoft 365 Copilot Agent Builder | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-10-06 | 06/10/2026 | false |
| 1703578312903895613 | Prompt Coach | Bernard Boeckx | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2025-09-24 | 24/09/2025 | false |
| -4854046988946515758 | Analista | Bernard Boeckx | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2025-12-04 | 04/12/2025 | false |
| -6108683094132630152 | Communication Coach | Dimitri Trenoye | Microsoft 365 Copilot Agent Builder | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-09-24 | 24/09/2026 | false |
| 7309458611439511774 | HIRA NOWA WERSJA | Daniel Zawada | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-02-19 | 19/02/2026 | false |
| 9015682119005382940 | Document Reviewer | Jayasimha Reddy | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-05-21 | 21/05/2026 | false |
| 4650027968165714652 | Prompt Coach | Eduardo Arnal Sarasola | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-04-20 | 20/04/2026 | false |
| 5683821330508581469 | Extractor SAP | Carolina Cabello Torres | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-08-18 | 18/08/2026 | false |
| -1171133094622149594 | Business Strategy Advisor | Bart Luysterman | Microsoft 365 Copilot Agent Builder | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-09-14 | 14/09/2026 | false |
| -4024456929495236543 | New Agent | Robert Kovac | Microsoft 365 Copilot Agent Builder | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-10-06 | 06/10/2026 | false |
| -4717973286083930224 | Experto Apple | Robert Kovac | Microsoft 365 Copilot Agent Builder | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-09-17 | 17/09/2026 | false |
| 3384952194572153656 | New Agent | Liesbeth De Schouwer | Microsoft 365 Copilot Agent Builder | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-11-03 | 03/11/2026 | false |
| 9068665142746304195 | News Finder: Placo & Market | Cyriel Bultinck | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-06-09 | 09/06/2026 | false |
| 1298440418881186001 | Analista Crédito VKM4 | Cyriel Bultinck | Microsoft 365 Copilot Agent Builder | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2026-09-01 | 01/09/2026 | false |
| -3051334545014204300 | Ideencoach | Carolin Lohmann | Etex Group (default) (Upgrade) | Microsoft 365 Copilot | Agent Builder | Available | Generative | 2025-08-05 | 05/08/2025 | false |

<details><summary>SQL</summary>

`sql
SELECT
              g.agent_key,
              g.agent_name,
              g.created_by,
              g.environment_name,
              g.model,
              g.platform,
              g.status,
              g.orchestration,
              COALESCE(g.created_on_date, DATE(TRY_TO_TIMESTAMP(ai.Created_on, 'MM/dd/yy')), DATE(TRY_TO_TIMESTAMP(ai.Created_on, 'dd/MM/yy')), DATE(TRY_TO_TIMESTAMP(ai.Created_on, 'yyyy-MM-dd')), DATE(TRY_TO_TIMESTAMP(ai.Created_on, 'MM/dd/yyyy')), DATE(TRY_TO_TIMESTAMP(ai.Created_on, 'dd/MM/yyyy'))) AS created_on_date,
              COALESCE(g.created_on_eu, DATE_FORMAT(COALESCE(g.created_on_date, DATE(TRY_TO_TIMESTAMP(ai.Created_on, 'MM/dd/yy')), DATE(TRY_TO_TIMESTAMP(ai.Created_on, 'dd/MM/yy')), DATE(TRY_TO_TIMESTAMP(ai.Created_on, 'yyyy-MM-dd')), DATE(TRY_TO_TIMESTAMP(ai.Created_on, 'MM/dd/yyyy')), DATE(TRY_TO_TIMESTAMP(ai.Created_on, 'dd/MM/yyyy'))), 'dd/MM/yyyy')) AS created_on_eu,
              g.is_no_auth
            FROM automation_d.silver.vw_agent_governance g
            LEFT JOIN (SELECT Item_ID, MAX(Created_on) AS Created_on FROM automation_d.silver.agents_inventory GROUP BY Item_ID) ai ON g.agent_id = ai.Item_ID
            WHERE g.is_valid_agent
              AND g.platform = 'Agent Builder'
`
`
</details>

