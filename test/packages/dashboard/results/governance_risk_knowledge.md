# Governance, Risk & Knowledge

Captured: **2026-11-07 07:24 UTC**

Default filters only (no cross-filter selections).

## Governance Health KPIs

Dataset: ds_add_gov_health

Rows returned: **1**

| valid_agents | at_risk_agents | risk_rate_pct | dormant_rate_pct |
| --- | --- | --- | --- |
| 2923 | 2899 | 99.2 | 95.1 |

### Values

- **valid_agents**: 2923
- **at_risk_agents**: 2899
- **risk_rate_pct**: 99.2
- **dormant_rate_pct**: 95.1

<details><summary>SQL</summary>

`sql
SELECT
              MEASURE(valid_agent_count) AS valid_agents,
              MEASURE(at_risk_agent_count) AS at_risk_agents,
              ROUND(100.0 * MEASURE(at_risk_agent_count) / MEASURE(total_agent_count), 1) AS risk_rate_pct,
              ROUND(100.0 * MEASURE(dormant_agent_count) / MEASURE(valid_agent_count), 1) AS dormant_rate_pct
            FROM automation_d.silver.metric_agent_governance
`
`
</details>

## Agent Lifecycle Funnel

Dataset: ds_add_gov_lifecycle

Rows returned: **3**

| stage | agent_count |
| --- | --- |
| Created (valid) | 2923 |
| Published | 2923 |
| Used (credit-linked) | 142 |

<details><summary>SQL</summary>

`sql
SELECT 'Created (valid)' AS stage, MEASURE(valid_agent_count) AS agent_count
            FROM automation_d.silver.metric_agent_governance
            UNION ALL
            SELECT 'Published', MEASURE(published_agent_count)
            FROM automation_d.silver.metric_agent_governance
            UNION ALL
            SELECT 'Used (credit-linked)', MEASURE(used_agent_count)
            FROM automation_d.silver.metric_agent_governance
`
`
</details>

## Risk by Category

Dataset: ds_add_gov_risk_category

Rows returned: **3**

| risk_category | agent_count |
| --- | --- |
| No Authentication | 24 |
| Orphaned / No Owner | 0 |
| Unmanaged Environment | 2896 |

<details><summary>SQL</summary>

`sql
SELECT 'No Authentication' AS risk_category, MEASURE(no_auth_count) AS agent_count
            FROM automation_d.silver.metric_agent_governance
            UNION ALL
            SELECT 'Orphaned / No Owner', MEASURE(orphan_agent_count)
            FROM automation_d.silver.metric_agent_governance
            UNION ALL
            SELECT 'Unmanaged Environment', MEASURE(unmanaged_env_agent_count)
            FROM automation_d.silver.metric_agent_governance
`
`
</details>

## Risk Concentration by Environment

Dataset: ds_add_gov_risk_by_env

Rows returned: **15**

| environment_name | risk_category | agent_count |
| --- | --- | --- |
| Power Platform CoE | No Authentication | 1 |
| Etex Group (default) (Upgrade) | No Authentication | 8 |
| ETEX-DEV-PowerPlatform | No Authentication | 13 |
| Leander Miele's Environment | No Authentication | 1 |
| ETEX-COPILOT-PowerPlatform | No Authentication | 1 |
| ETEX-PROD-PowerPlatform | Unmanaged Environment | 2 |
| Copilot Studio | Unmanaged Environment | 213 |
| Etex Group (default) (Upgrade) | Unmanaged Environment | 1573 |
| ETEX-DEV-PowerPlatform | Unmanaged Environment | 130 |
| DEV-PORTAL | Unmanaged Environment | 1 |
| Leander Miele's Environment | Unmanaged Environment | 6 |
| ETEX-COPILOT-PowerPlatform | Unmanaged Environment | 41 |
| Microsoft 365 Copilot Agent Builder | Unmanaged Environment | 922 |
| ETEX-POC-Training | Unmanaged Environment | 6 |
| ETEX-QUAL-PowerPlatform | Unmanaged Environment | 2 |

<details><summary>SQL</summary>

`sql
SELECT environment_name, 'No Authentication' AS risk_category,
                   COUNT(DISTINCT agent_key) AS agent_count
            FROM automation_d.silver.vw_agent_governance
            WHERE is_no_auth AND environment_name IS NOT NULL
            GROUP BY environment_name
            UNION ALL
            SELECT environment_name, 'Orphaned / No Owner', COUNT(DISTINCT agent_key)
            FROM automation_d.silver.vw_agent_governance
            WHERE NOT is_valid_agent AND environment_name IS NOT NULL
            GROUP BY environment_name
            UNION ALL
            SELECT environment_name, 'Unmanaged Environment', COUNT(DISTINCT agent_key)
            FROM automation_d.silver.vw_agent_governance
            WHERE is_valid_agent AND NOT is_managed AND environment_name IS NOT NULL
            GROUP BY environment_name
`
`
</details>

## Owners Carrying Most Risk

Dataset: ds_add_gov_owner_risk

Rows returned: **15**

| created_by | at_risk_count |
| --- | --- |
| DJ Jadhav | 71 |
| Kamile Ziulyte | 60 |
| Hermann Krasselt | 42 |
| Mohamed Safwat | 35 |
| Tadej Lazar | 34 |
| Liesbeth De Schouwer | 34 |
| Noël Vranckx | 33 |
| Yogesh Kalme (External) | 28 |
| Cyriel Bultinck | 25 |
| Leander Miele | 23 |
| Mariano Adad | 23 |
| Matthew Harris | 22 |
| Venkata Siva Sai Akhil Annam (External) | 19 |
| Etex IT SharePoint Admin | 19 |
| Timmy Melotte | 19 |

<details><summary>SQL</summary>

`sql
SELECT created_by, COUNT(DISTINCT agent_key) AS at_risk_count
            FROM automation_d.silver.vw_agent_governance
            WHERE is_valid_agent
              AND (is_no_auth OR NOT is_managed)
            GROUP BY created_by
            ORDER BY at_risk_count DESC
            LIMIT 15
`
`
</details>

## Prioritized Remediation Queue

Dataset: ds_add_gov_remediation

Rows returned: **2899**; showing first 25

| agent_name | platform | created_by | environment_name | status | authentication | usage_status | created_on_date | created_on_eu | risk_reasons | severity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AI Finance V3 Blob Storage | Copilot Studio | Etex IT SharePoint Admin | ETEX-DEV-PowerPlatform | Available | None | Dormant | 2024-05-23 | 23/05/2024 | No Auth, Unmanaged Env | 3 |
| Adaptive Card Gallery | Copilot Studio | Robert Kovac | ETEX-COPILOT-PowerPlatform | Available | None | Dormant | 2025-10-15 | 15/10/2025 | No Auth | 3 |
| Adaptive Card Gallery | Copilot Studio | Jo-Mei Hsiao | ETEX-DEV-PowerPlatform | Available | None | Dormant | 2025-05-20 | 20/05/2025 | No Auth | 3 |
| Adaptive Card Gallery | Copilot Studio | JESLIN D SILVA (External) | Power Platform CoE | Available | None | Dormant | 2025-10-16 | 16/10/2025 | No Auth | 3 |
| Agent 1 | Copilot Studio | Jose Cartagena Castaneda | Etex Group (default) (Upgrade) | Available | None | Dormant | 2026-01-07 | 07/01/2026 | No Auth, Unmanaged Env | 3 |
| Agent 2 | Copilot Studio | Kevin Bodart | Etex Group (default) (Upgrade) | Available | None | Dormant | 2025-08-26 | 26/08/2025 | No Auth, Unmanaged Env | 3 |
| Agent Flora | Copilot Studio | Peter Castelain (Leaver) | Etex Group (default) (Upgrade) | Available | None | Dormant | 2024-12-30 | 30/12/2024 | No Auth, Unmanaged Env | 3 |
| Bot 1 | Copilot Studio | Victor Hugo Aguirre | Etex Group (default) (Upgrade) | Available | None | Dormant | 2023-10-02 | 02/10/2023 | No Auth, Unmanaged Env | 3 |
| Bot 1 | Copilot Studio | Yusa Kayra SALTAN | Etex Group (default) (Upgrade) | Available | None | Dormant | 2023-09-29 | 29/09/2023 | No Auth, Unmanaged Env | 3 |
| Bristol Hackathon - Local Files | Copilot Studio | Kshitij Rawat (Leaver) | ETEX-DEV-PowerPlatform | Available | None | Dormant | 2024-10-15 | 15/10/2024 | No Auth, Unmanaged Env | 3 |
| Bristol Hackathon - SiniChat  | Copilot Studio | Etex IT SharePoint Admin | ETEX-DEV-PowerPlatform | Available | None | Dormant | 2024-10-15 | 15/10/2024 | No Auth, Unmanaged Env | 3 |
| Contoso Customer Service | Copilot Studio | Noël Vranckx | Leander Miele's Environment | Available | None | Dormant | 2025-02-25 | 25/02/2025 | No Auth, Unmanaged Env | 3 |
| Copilot 1 | Copilot Studio | Etex IT SharePoint Admin | ETEX-DEV-PowerPlatform | Available | None | Dormant | 2024-04-18 | 18/04/2024 | No Auth, Unmanaged Env | 3 |
| Copilot 1 | Copilot Studio | Yunus JAMIL | Etex Group (default) (Upgrade) | Available | None | Dormant | 2023-11-23 | 23/11/2023 | No Auth, Unmanaged Env | 3 |
| GAM Agent | Copilot Studio | Bart Lens (External) | ETEX-DEV-PowerPlatform | Available | None | Dormant | 2024-11-28 | 28/11/2024 | No Auth, Unmanaged Env | 3 |
| GAM assistant | Copilot Studio | DJ Jadhav | ETEX-DEV-PowerPlatform | Available | None | Dormant | 2025-07-02 | 02/07/2025 | No Auth, Unmanaged Env | 3 |
| GAM learning coach | Copilot Studio | DJ Jadhav | ETEX-DEV-PowerPlatform | Available | None | Dormant | 2025-07-02 | 02/07/2025 | No Auth, Unmanaged Env | 3 |
| InternalHRChatbot Yogesh | Copilot Studio | Marius Raila | Etex Group (default) (Upgrade) | Available | None | Used | 2025-03-27 | 27/03/2025 | No Auth, Unmanaged Env | 3 |
| SiniAgent | Copilot Studio | Kim Siefert | ETEX-DEV-PowerPlatform | Available | None | Dormant | 2024-11-19 | 19/11/2024 | No Auth, Unmanaged Env | 3 |
| SiniAgents | Copilot Studio | DJ Jadhav | ETEX-DEV-PowerPlatform | Available | None | Dormant | 2024-11-21 | 21/11/2024 | No Auth, Unmanaged Env | 3 |
| Siniat-Copilot | Copilot Studio | Etex IT SharePoint Admin | ETEX-DEV-PowerPlatform | Available | None | Dormant | 2024-04-23 | 23/04/2024 | No Auth, Unmanaged Env | 3 |
| Siniat-CopilotV2 | Copilot Studio | Praveen kumar A (External) | ETEX-DEV-PowerPlatform | Available | None | Dormant | 2024-05-03 | 03/05/2024 | No Auth, Unmanaged Env | 3 |
| SiniatOpenAIChatBot - POC | Copilot Studio | DJ Jadhav | ETEX-DEV-PowerPlatform | Available | None | Dormant | 2024-05-02 | 02/05/2024 | No Auth, Unmanaged Env | 3 |
| Travel Guidelines Copilot | Copilot Studio | Aneta Łysek-Hoła | Etex Group (default) (Upgrade) | Available | None | Dormant | 2025-01-09 | 09/01/2025 | No Auth, Unmanaged Env | 3 |
|  | Agent Builder | Aneta Łysek-Hoła | Etex Group (default) (Upgrade) | Available | Microsoft Entra | Dormant | 2025-05-23 | 23/05/2025 | Unmanaged Env | 1 |

<details><summary>SQL</summary>

`sql
SELECT agent_name, platform, created_by, environment_name, status,
                   authentication, usage_status, created_on_date, created_on_eu,
                   concat_ws(', ',
                     CASE WHEN is_no_auth THEN 'No Auth' END,
                     CASE WHEN NOT is_valid_agent THEN 'No Owner' END,
                     CASE WHEN is_valid_agent AND NOT is_managed THEN 'Unmanaged Env' END,
                     CASE WHEN is_valid_agent AND coalesce(status, '-') <> 'Available' THEN 'Draft' END) AS risk_reasons,
                   greatest(
                     CASE WHEN is_no_auth THEN 3 ELSE 0 END,
                     CASE WHEN NOT is_valid_agent THEN 2 ELSE 0 END,
                     CASE WHEN is_valid_agent AND NOT is_managed THEN 1 ELSE 0 END) AS severity
            FROM automation_d.silver.vw_agent_governance
            WHERE is_no_auth
               OR (NOT is_valid_agent)
               OR (is_valid_agent AND NOT is_managed)
            ORDER BY severity DESC, agent_name
`
`
</details>

## Agent x Knowledge Base

Dataset: ds_kb_detail

Rows returned: **2490**; showing first 25

| agent_id | agent_name | agent_owner | environment_name | kb_key | kb_display_name | kb_type | kb_value | kb_agent_count | is_shared | in_inventory |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d655ae30-4876-ef11-a671-000d3ab4ae73 | Document Understanding POC | Kavya Payyanat | Etex Group (default) (Upgrade) | a34fdbe60edfaf516076bd262a8e62d9 | Certificate Aspa UKP-E 2023-04-04 - 2.pdf | File | Certificate%20Aspa%20UKP-E%202023-04-04%20-%202.pdf | 2 | true | true |
| d655ae30-4876-ef11-a671-000d3ab4ae73 | Document Understanding POC | Kavya Payyanat | Etex Group (default) (Upgrade) | a3477eab6453c47b4322a4d0285fc6ff | EtexRPA | SharePointSearchSource | site - https://etexgroup.sharepoint.com/sites/EtexRPA | 1 | false | true |
| b6ef3cb7-ea36-f011-8c4d-6045bddfab5c | Market intelligence repository | Eric Lox | Etex Group (default) (Upgrade) | 76893a8f86b1c6ba1c7f91c1ba9e794e | Market intelligence repository | SharePointSearchSource | site - https://etexgroup.sharepoint.com/teams/exterior-market-intelligence--benchmarking/Market%20intelligence%20repository | 2 | true | true |
| c598597a-6e23-f111-8342-7c1e52371f7e | Agent | William Gibbs | Etex Group (default) (Upgrade) | 097f17675088502a671ce45adb758c3b | Etex_and_URSA_Office_Locations_ready_filled_v2.xlsx | File | Etex_and_URSA_Office_Locations_ready_filled_v2.xlsx | 1 | false | true |
| c598597a-6e23-f111-8342-7c1e52371f7e | Agent | William Gibbs | Etex Group (default) (Upgrade) | cf08ba37e7c6ea71b09f74c564ca275e | Etex Travel  Expense Policy 2024 V1.3.pdf | File | Etex%20Travel%20%20Expense%20Policy%202024%20V1.3.pdf | 1 | false | true |
| c598597a-6e23-f111-8342-7c1e52371f7e | Agent | William Gibbs | Etex Group (default) (Upgrade) | 2a1e2dc63c95e2ccd9a5664149c826b8 | Copy of Corporate Hotels List 2025.xlsx | File | Copy%20of%20Corporate%20Hotels%20List%202025.xlsx | 1 | false | true |
| c598597a-6e23-f111-8342-7c1e52371f7e | Agent | William Gibbs | Etex Group (default) (Upgrade) | 994dc1be727cfd0f4607b36927662b25 | Etex UK Insulation Ltd Travel & Expenses Policy - January 2026 V3.docx | File | Etex%20UK%20Insulation%20Ltd%20Travel%20%26%20Expenses%20Policy%20-%20January%202026%20V3.docx | 1 | false | true |
| 6c99ecba-a773-f011-b4cb-000d3ab9040f | EHS Help Agent | Rupesh Aragonda | Etex Group (default) (Upgrade) | d77fc5341dd671e3643eb43b2508856a | 01. Policies | SharePointSearchSource | site - https://etexgroup.sharepoint.com/teams/bema-ehs-info-v7/Shared%20Documents/EHS%20Corporate%20Documents/01.%20Policies | 2 | true | true |
| 6c99ecba-a773-f011-b4cb-000d3ab9040f | EHS Help Agent | Rupesh Aragonda | Etex Group (default) (Upgrade) | 732aadb9b55840df2f8fa298e1a8c1ee | 02. Standards | SharePointSearchSource | site - https://etexgroup.sharepoint.com/teams/bema-ehs-info-v7/Shared%20Documents/EHS%20Corporate%20Documents/02.%20Standards | 2 | true | true |
| 6c99ecba-a773-f011-b4cb-000d3ab9040f | EHS Help Agent | Rupesh Aragonda | Etex Group (default) (Upgrade) | db665867b3f0c291c3a859de88133ed6 | EHS Corporate Documents | SharePointSearchSource | site - https://etexgroup.sharepoint.com/teams/bema-ehs-info-v7/Shared%20Documents/EHS%20Corporate%20Documents | 13 | true | true |
| 4d76055a-d86f-f111-ab0c-7ced8d949855 | Project Info Chatbot Polaris FSI | Karen Verrecas | ETEX-POC-Training | 82c731b8c5e11d01bddcd6e8ce49f1bb | Documenten | SharePointSearchSource | site - https://etexgroup.sharepoint.com/teams/fsi-migration/Shared%20Documents | 1 | false | false |
| bc80fb98-d4d8-ef11-8eea-000d3ada7874 | Beroe Agent | Leander Miele | Etex Group (default) (Upgrade) | 971a982b61ae37502385771152596b44 | https://abi.beroelive.ai/ | PublicSiteSearchSource | site - https://abi.beroelive.ai/ | 1 | false | true |
| 0bf12b66-803d-f111-88b4-000d3ada256d | Real Estate Info Assistant 1 | Diwakar Jadhav | ETEX-DEV-PowerPlatform | 65431d98d986838480d70ca3a6bd4dfc | Full Real Estate Database | FederatedStructuredSearchSource | connectionProperties - mode: | 34 | true | true |
| 1f62669d-df22-f111-8341-6045bd94c515 | Tudor_Agent | Tudor Bacalu | ETEX-POC-Training | 3a51878e24134fce79afb488ff3c3183 | IT_Company_QA (1) 1.docx | File | IT_Company_QA%20(1)%201.docx | 1 | false | false |
| 1f62669d-df22-f111-8341-6045bd94c515 | Tudor_Agent | Tudor Bacalu | ETEX-POC-Training | d294d0fbf951974812ac4f39b4dd9513 | https://etexgroup.com/ | PublicSiteSearchSource | site - https://etexgroup.com/ | 1 | false | false |
| c6638219-50fe-4071-8fc5-2c59b1359639 | Service Operations Agent | SYSTEM | Sigmat Test | a5baf734b4770161f4f0914c29894179 | Instructions.txt | File | Instructions.txt | 4 | true | false |
| c6638219-50fe-4071-8fc5-2c59b1359639 | Service Operations Agent | SYSTEM | Sigmat Test | 074a41294a87fc80bf2e9a809684a7b7 | https://learn.microsoft.com/en-us/dynamics365 | PublicSiteSearchSource | site - https://learn.microsoft.com/en-us/dynamics365 | 4 | true | false |
| 943ab2cc-d472-f011-b4cb-6045bde07e40 | Agent | Diwakar Jadhav | ETEX-DEV-PowerPlatform | 65431d98d986838480d70ca3a6bd4dfc | upn issue | FederatedStructuredSearchSource | connectionProperties - mode: | 34 | true | true |
| f9dcbb2c-f2b4-4bef-a12d-87b5abe8d9b0 | FC Agent - PoC | Nektaria Mariolou | ETEX-COPILOT-PowerPlatform | d35ea8db53f25120111064be1560cfb1 | FC-SP-09.01. Curing Operations.pdf | File | FC-SP-09.01.%20Curing%20Operations.pdf | 2 | true | true |
| f9dcbb2c-f2b4-4bef-a12d-87b5abe8d9b0 | FC Agent - PoC | Nektaria Mariolou | ETEX-COPILOT-PowerPlatform | 630a039c2b47584b2bfcda260ef2b818 | TPC Type Test & TS Weight determination amount of dry coat.pdf | File | TPC%20Type%20Test%20%26%20TS%20Weight%20determination%20amount%20of%20dry%20coat%20-%20V.01_01.2021.pdf | 2 | true | true |
| f9dcbb2c-f2b4-4bef-a12d-87b5abe8d9b0 | FC Agent - PoC | Nektaria Mariolou | ETEX-COPILOT-PowerPlatform | b5972185e403fdab66913fea02f9b236 | TP00032 - Product Density, moisture content and porosity - V.01_09.2018.pdf | File | TP00032%20-%20Product%20Density%2C%20moisture%20content%20and%20porosity%20-%20V.01_09.2018.pdf | 2 | true | true |
| f9dcbb2c-f2b4-4bef-a12d-87b5abe8d9b0 | FC Agent - PoC | Nektaria Mariolou | ETEX-COPILOT-PowerPlatform | 4b49c60b45c043ef7708ac9f60969d6d | TP00035 - Deformation measurement Cedral - V.01_01.2021.pdf | File | TP00035%20-%20Deformation%20measurement%20Cedral%20-%20V.01_01.2021.pdf | 2 | true | true |
| f9dcbb2c-f2b4-4bef-a12d-87b5abe8d9b0 | FC Agent - PoC | Nektaria Mariolou | ETEX-COPILOT-PowerPlatform | 017feff26442ae7feaf5876d8de9b823 | TP00016 - Process Imhoff Cone  - V.02_04.2023.pdf | File | TP00016%20-%20Process%20Imhoff%20Cone%20%20-%20V.02_04.2023.pdf | 2 | true | true |
| f9dcbb2c-f2b4-4bef-a12d-87b5abe8d9b0 | FC Agent - PoC | Nektaria Mariolou | ETEX-COPILOT-PowerPlatform | d1f426f372dc99441129413727db277c | Troubleshooting | SharePointSearchSource | site - https://etexgroup.sharepoint.com/sites/competence-center-fibre-cement/Troubleshooting | 2 | true | true |
| f9dcbb2c-f2b4-4bef-a12d-87b5abe8d9b0 | FC Agent - PoC | Nektaria Mariolou | ETEX-COPILOT-PowerPlatform | 60f2a3c19670cbede1262a5af2521da6 | Process Manual FC Cellulose.pdf | File | Process%20Manual%20FC%20Cellulose.pdf | 2 | true | true |

<details><summary>SQL</summary>

`sql
SELECT
              agent_id,
              agent_name,
              agent_owner,
              environment_name,
              kb_key,
              kb_display_name,
              kb_type,
              kb_value,
              kb_agent_count,
              is_shared,
              in_inventory
            FROM automation_d.silver.fact_agent_knowledge_source
`
`
</details>

## Grounding Coverage

Dataset: ds_kb_coverage

Rows returned: **2185**; showing first 25

| agent_id | environment_name | is_valid_studio | has_knowledge_sources | is_detail_unavailable |
| --- | --- | --- | --- | --- |
| d655ae30-4876-ef11-a671-000d3ab4ae73 | Etex Group (default) (Upgrade) | true | true | false |
| b6ef3cb7-ea36-f011-8c4d-6045bddfab5c | Etex Group (default) (Upgrade) | true | true | false |
| c598597a-6e23-f111-8342-7c1e52371f7e | Etex Group (default) (Upgrade) | true | true | false |
| 1b0d5219-262f-4a8f-92ab-b1fd6cf8b78e | Sigmat Test |  | false | true |
| 83ba4369-b659-f111-bec7-7c1e52372b22 | ETEX-DEV-PowerPlatform | true | false | true |
| d6d8ea76-fbdf-46d7-9aa1-e852d2e35277 | Etex Group (default) (Upgrade) | false | false | true |
| 00e09e7c-42ec-4619-96f1-9149ff042c52 | Etex Group (default) (Upgrade) | false | false | true |
| 8e06e5bd-4c0c-49bd-8323-0905d06653b1 | Etex Group (default) (Upgrade) | false | false | true |
| 8164a772-8a0d-49c6-b02e-a0093d906032 | Etex Group (default) (Upgrade) |  | false | true |
| 5446651e-28e0-4ffd-8623-9d6fe6246031 | Etex Group (default) (Upgrade) | false | false | true |
| e4238446-4af1-4f25-887a-c19527ffce24 | Etex Group (default) (Upgrade) | false | false | true |
| 102d30c6-1a53-4eec-a87a-e8e0754ca3d1 | Etex Group (default) (Upgrade) | false | false | true |
| 700ac2ce-52a2-42e4-b507-3350719018d7 | Etex Group (default) (Upgrade) | false | false | true |
| 9c445d73-aa55-f111-a825-7c1e52371f57 | ETEX AP MarComm Team |  | false | true |
| aaba1433-b94b-4847-929a-287e8dfe0ca3 | Etex Group (default) (Upgrade) | false | false | true |
| 816d026d-1c92-49d4-8f95-aba7c7c26814 | Etex Group (default) (Upgrade) | false | false | true |
| f571b6d3-3446-49b9-b533-7c5411b16336 | Etex Group (default) (Upgrade) | false | false | true |
| 6c99ecba-a773-f011-b4cb-000d3ab9040f | Etex Group (default) (Upgrade) | true | true | false |
| 7ee79069-5e2d-ef11-840a-0022489d3cc7 | Etex Group (default) (Upgrade) | true | false | true |
| edaaaf8a-84f6-4e2a-b9f1-dc0048424738 | Development (Upgrade) |  | false | true |
| 1bb301a8-1197-f111-8075-7ced8d0fb41d | DEV-PORTAL | true | false | true |
| 4d76055a-d86f-f111-ab0c-7ced8d949855 | ETEX-POC-Training |  | true | false |
| 3855b671-b42d-4257-bc47-ef634391207a | Etex Group (default) (Upgrade) | false | false | true |
| 1de83a4f-42a9-4be0-8bd8-da131df99682 | Etex Group (default) (Upgrade) | false | false | true |
| 120e34ff-d3de-45f6-adc3-7cedde096abc | Etex Group (default) (Upgrade) | false | false | true |

<details><summary>SQL</summary>

`sql
SELECT
              agent_id,
              environment_name,
              is_valid_studio,
              has_knowledge_sources,
              is_detail_unavailable
            FROM automation_d.silver.vw_agent_knowledge
`
`
</details>

