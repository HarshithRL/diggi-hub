# Databricks notebook source
# MAGIC %md
# MAGIC ### Source for now databricks volume 

# COMMAND ----------

Volume_path = "/Volumes/harshith_r/bronze/landing"

# COMMAND ----------

# MAGIC %md
# MAGIC #### Northvale 
# MAGIC
# MAGIC # Northvale Building Solutions: company design and synthetic data spec
# MAGIC
# MAGIC Project: DS-001 Customer Churn and Retention Intelligence (Manufacturing). Status: draft for Boss to confirm. All data is synthetic. "Northvale" is a placeholder name; check it for clashes before public use.
# MAGIC
# MAGIC ## 1. Purpose
# MAGIC
# MAGIC Give the hackathon a believable multinational so the pipeline, model, agent and human review are demonstrated as they would run at full scale. The generator can scale volumes by a parameter.
# MAGIC
# MAGIC ## 2. Company at a glance
# MAGIC
# MAGIC | Item | Value |
# MAGIC |---|---|
# MAGIC | Revenue (fictional) | €4.2B per year |
# MAGIC | Divisions / categories / product families | 4 / 13 / 52 |
# MAGIC | SKUs generated | about 180 |
# MAGIC | Plants | 9 plants in 6 countries |
# MAGIC | Selling countries | 14 |
# MAGIC | Modelled customer accounts | 2,400 (a representative slice of the book) |
# MAGIC | History | 36 months |
# MAGIC | Currency | EUR only |
# MAGIC
# MAGIC ## 3. Portfolio
# MAGIC
# MAGIC | Division | Revenue share | Categories |
# MAGIC |---|---|---|
# MAGIC | Interior Systems | 34% | Plasterboard, ceiling tiles, metal framing, jointing compounds |
# MAGIC | Insulation | 26% | Mineral wool, PIR boards, technical insulation |
# MAGIC | Facade and Cladding | 22% | Fibre cement panels, render and external insulation systems, rainscreen systems |
# MAGIC | Roofing and Waterproofing | 18% | Roof tiles, bitumen membranes, underlays and roof accessories |
# MAGIC
# MAGIC Customers buy across divisions, so churn often shows first as a shrinking product mix.
# MAGIC
# MAGIC ## 4. Footprint
# MAGIC
# MAGIC | Region | Plants | Selling countries |
# MAGIC |---|---|---|
# MAGIC | DACH | Germany × 2 | Germany, Austria, Switzerland |
# MAGIC | Benelux | Netherlands × 1 | Netherlands, Belgium |
# MAGIC | France | France × 2 | France |
# MAGIC | Iberia | Spain × 1 | Spain, Portugal |
# MAGIC | Nordics | Sweden × 1 | Sweden, Norway, Denmark |
# MAGIC | CEE | Poland × 2 | Poland, Czechia, Hungary |
# MAGIC
# MAGIC Each product family is made in one to three plants. Each order line ships from a named plant.
# MAGIC
# MAGIC ## 5. Customer landscape
# MAGIC
# MAGIC | Type | Accounts | Revenue share | 90-day churn | How they leave |
# MAGIC |---|---|---|---|---|
# MAGIC | National distributors | 150 | 30% | 5% | Move volume after a price rise or service failure |
# MAGIC | Regional merchants | 600 | 24% | 9% | Drift to a cheaper local supplier |
# MAGIC | Installers and contractors | 1,000 | 14% | 14% | Sensitive to late deliveries and quality |
# MAGIC | Prefab and OEM | 200 | 8% | 8% | Project-driven; long gaps are normal |
# MAGIC | Retail chains | 70 | 9% | 4% | Range decisions, rare but large |
# MAGIC | Large contractors | 230 | 11% | 11% | Project end or price-led tendering |
# MAGIC | Export agents | 150 | 4% | 12% | Currency and freight sensitivity |
# MAGIC
# MAGIC Overall churn is about 11% per 90 days (imbalanced on purpose). Tiers (strategic, key, core, tail) are assigned by revenue; the top 3% of accounts carry roughly 35% of revenue.
# MAGIC
# MAGIC ## 6. Built-in churn stories
# MAGIC
# MAGIC Each story is injected at a planned date, and the true driver of each affected customer is written to a hidden answer key.
# MAGIC
# MAGIC | ID | Story | Signal in the data | Affected |
# MAGIC |---|---|---|---|
# MAGIC | S1 | Plant outage | Late-delivery rate jumps for customers served by that plant | Installers, distributors in the region |
# MAGIC | S2 | Price increase on one division | Quote conversion falls; value drops in that division first | Merchants, distributors |
# MAGIC | S3 | Defective production batch | Complaint and return spike on specific products, then credit notes | Buyers of that batch |
# MAGIC | S4 | Account manager leaves | CRM contacts stop; orders decline later | That manager's customers |
# MAGIC | S5 | New competitor in a region | Gradual share-of-wallet loss, no complaints | Merchants in the region |
# MAGIC | S6 | Housing slowdown (trap) | Order value falls across a country, customers stay | All customers in the country; must not be over-flagged |
# MAGIC
# MAGIC A few customers also churn with no story (random churn).
# MAGIC
# MAGIC **Answer key.** `gen_truth_churn_driver` (customer, story ID, start date) is never a feature. It is used after modelling to check that SHAP drivers and the agent's evidence point to the real cause, and that S6 customers are not over-flagged.
# MAGIC
# MAGIC ## 7. Scale framing for the pitch
# MAGIC
# MAGIC | Item | Real MNC | Our synthetic version |
# MAGIC |---|---|---|
# MAGIC | Customer accounts | 20,000 or more | 2,400 |
# MAGIC | Order lines | Millions per year | About 150,000 over 36 months |
# MAGIC | Source systems | Several ERPs | ERP, CRM, logistics, quality, service |
# MAGIC | Currencies | Many | EUR only |
# MAGIC | Pipeline | Incremental, governed | Same design, smaller volume |
# MAGIC
# MAGIC Say: the design, data model, governance and human review are built as at full scale; volumes scale by a generator parameter. Do not claim real customer counts or production-grade accuracy.
# MAGIC
# MAGIC ## 8. Data model additions
# MAGIC
# MAGIC | Addition | Reason |
# MAGIC |---|---|
# MAGIC | `dim_plant` (plant, country, region, capacity) | Plant outage story |
# MAGIC | `dim_product` gains division, category, family | Portfolio hierarchy and mix features |
# MAGIC | `dim_customer` gains customer type, tier, parent group, rebate agreement flag, country | Segment behaviour and group accounts |
# MAGIC | `fact_price_event` (division, region, date, change %) | Price increase story |
# MAGIC | `ext_market_index` (country, month, construction activity index) | Slowdown story and drift signal |
# MAGIC | `gen_truth_churn_driver` | Hidden answer key |
# MAGIC | Plant ID on `fact_delivery` and `fact_sales_order_line` | Trace late deliveries to plants |
# MAGIC
# MAGIC ## 9. Generation plan
# MAGIC
# MAGIC 1. Reference data: plants, products (about 180 SKUs from 52 families), regions, about 60 account managers, calendar and seasonality curves.
# MAGIC 2. Customers: 2,400 accounts by type, tier, region and parent group, each with a baseline purchasing profile (frequency, basket, product mix).
# MAGIC 3. Baseline behaviour: orders, lines, deliveries, invoices, quotes, tickets and CRM contacts, with noise and seasonality.
# MAGIC 4. Inject stories S1 to S6 at planned dates and write the answer key.
# MAGIC 5. Churn events: customers with a story leave with a probability that depends on severity; a few leave with no story.
# MAGIC 6. Inject data defects (duplicates, text dates, spelling variants, missing values, orphan rows) and write raw files to a volume.
# MAGIC 7. Self-checks: churn rate near 11%, segment mix, per-story effect sizes, missing rates, no future leakage.
# MAGIC
# MAGIC Fixed random seed and a config file make the run reproducible.
# MAGIC
# MAGIC ## 10. Assumptions and open questions
# MAGIC
# MAGIC - Company name and four divisions are proposals, not confirmed.
# MAGIC - Churn is behavioural: next 90 days of order value below 50% of the prior 12-month average per 90 days. Only customers with at least 3 orders in the prior 12 months are labelled.
# MAGIC - 2,400 accounts, 36 months and the churn rates per segment are my proposals.
# MAGIC - Sector wording in the pitch: building materials versus generic manufacturing. To decide.
# MAGIC - Generator as plain Python files or a Databricks notebook, and whether a reviewer must run on Databricks. To decide.
# MAGIC

# COMMAND ----------

