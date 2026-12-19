# Northvale silver — typed, deduplicated, keyed curated layer
# Reads bronze streaming tables (batch) and publishes harshith_r.silver.* MVs.

from functools import reduce

from pyspark import pipelines as dp
from pyspark.sql import functions as F, Window

# Self-contained (SDP isolates modules — no cross-file imports).
SILVER = spark.conf.get("silver_schema", "sliver")
LINEAGE = ["_source_system", "_source_file", "_extract_ts", "_ingested_at"]


def _b(name: str):
    return spark.read.table(name)


def parse_date(col: str):
    c = F.trim(F.col(col))
    return (
        F.when(c.rlike(r"^\d{4}-\d{2}-\d{2}"), F.to_date(F.substring(c, 1, 10), "yyyy-MM-dd"))
        .when(c.rlike(r"^\d{2}\.\d{2}\.\d{4}$"), F.to_date(c, "dd.MM.yyyy"))
        .when(c.rlike(r"^\d{2}/\d{2}/\d{4}"), F.to_date(F.substring(c, 1, 10), "MM/dd/yyyy"))
    )


def parse_ts(col: str):
    c = F.trim(F.col(col))
    return (
        F.when(
            c.rlike(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}"),
            F.to_timestamp(F.substring(c, 1, 19), "yyyy-MM-dd'T'HH:mm:ss"),
        )
        .when(c.rlike(r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}$"), F.to_timestamp(c, "MM/dd/yyyy HH:mm"))
        .when(c.rlike(r"^\d{4}-\d{2}-\d{2}$"), F.to_timestamp(F.to_date(c, "yyyy-MM-dd")))
    )


def num(col: str):
    return F.expr(f"try_cast(regexp_replace({col}, ',', '.') AS DOUBLE)")


def latest(df, key):
    w = Window.partitionBy(*key).orderBy(F.col("_extract_ts").desc(), F.col("_source_file").desc())
    return df.withColumn("_rn", F.row_number().over(w)).where("_rn = 1").drop("_rn")


def _q(df, table: str, key_col: str, rule: str):
    return df.select(
        F.lit(table).alias("source_table"),
        F.col(key_col).cast("string").alias("business_key"),
        F.lit(rule).alias("rule"),
        F.to_json(F.struct(*[F.col(c) for c in df.columns])).alias("raw_record"),
        F.current_timestamp().alias("quarantined_at"),
    )


# ---- dimensions ----

@dp.materialized_view(name=f"{SILVER}.dim_plant", comment="Silver plants")
def dim_plant():
    return _b("erp_plants").select(
        "plant_code", "plant_name", "country", "region",
        num("capacity_index").alias("capacity_index"), *LINEAGE,
    )


@dp.materialized_view(name=f"{SILVER}.dim_product", comment="Silver products")
def dim_product():
    return latest(_b("erp_products").withColumn("material_no", F.trim("material_no")), ["material_no"]).select(
        "material_no", "description", "division_code", "division_name", "category_code", "category_name",
        "family_code", "base_unit",
        num("list_price_eur_2021").alias("list_price_eur_2021"),
        num("std_margin_pct").alias("std_margin_pct"),
        F.split("producing_plants", r"\|").alias("producing_plants"), *LINEAGE,
    )


@dp.materialized_view(name=f"{SILVER}.dim_account_manager", comment="Silver account managers")
def dim_account_manager():
    return _b("crm_users").select(
        F.col("am_id").alias("account_manager_id"), "am_name", "region", "team",
        parse_date("hire_date").alias("hire_date"), parse_date("leave_date").alias("leave_date"),
        *LINEAGE,
    )


@dp.materialized_view(name=f"{SILVER}.dim_account_owner_history", comment="Silver AM ownership history")
def dim_account_owner_history():
    return _b("crm_account_owner_history").select(
        "crm_account_id", F.col("am_id").alias("account_manager_id"),
        parse_date("valid_from").alias("valid_from"), parse_date("valid_to").alias("valid_to"),
        *LINEAGE,
    )


@dp.materialized_view(name=f"{SILVER}.xref_crm_erp_customer", comment="CRM↔ERP customer crosswalk")
def xref_crm_erp_customer():
    erp = latest(_b("erp_customers"), ["customer_no"])
    crm = latest(_b("crm_accounts"), ["crm_account_id"])
    norm = lambda c: F.upper(F.regexp_replace(F.trim(F.col(c)), r"\s+", " "))
    crm_direct = (
        crm.where(F.col("erp_customer_no").isNotNull())
        .select(
            "crm_account_id",
            F.col("erp_customer_no").alias("customer_no"),
            F.lit("erp_customer_no").alias("xref_method"),
        )
    )
    erp_names = erp.select("customer_no", norm("name").alias("nkey"), "country")
    name_hits = (
        crm.where(F.col("erp_customer_no").isNull())
        .select("crm_account_id", norm("account_name").alias("nkey"), "country")
        .join(erp_names, ["nkey", "country"])
    )
    n_hits = name_hits.groupBy("crm_account_id").count()
    crm_by_name = (
        name_hits.join(n_hits.where("count = 1"), "crm_account_id")
        .select("crm_account_id", "customer_no", F.lit("name_and_country").alias("xref_method"))
    )
    return crm_direct.unionByName(crm_by_name)


@dp.materialized_view(name=f"{SILVER}.dim_customer", comment="Silver customer (ERP master + CRM attrs)")
def dim_customer():
    erp = latest(_b("erp_customers"), ["customer_no"]).alias("e")
    crm = latest(_b("crm_accounts"), ["crm_account_id"]).alias("c")
    xref = spark.read.table(f"{SILVER}.xref_crm_erp_customer").alias("x")
    owner_hist = spark.read.table(f"{SILVER}.dim_account_owner_history")
    current_owner = owner_hist.where("valid_to IS NULL").select("crm_account_id", "account_manager_id")
    type_norm = (
        F.when(F.lower("customer_type").contains("install"), "INSTALLER")
        .when(F.lower("customer_type").contains("large"), "LARGE_CONTR")
        .when(F.lower("customer_type").contains("merch"), "REG_MERCH")
        .when(F.lower("customer_type").contains("distrib"), "NAT_DIST")
        .when(F.lower("customer_type").rlike("prefab|oem"), "PREFAB_OEM")
        .when(F.lower("customer_type").contains("retail"), "RETAIL")
        .when(F.lower("customer_type").contains("exp"), "EXPORT")
    )
    return (
        erp.join(xref, "customer_no", "left")
        .join(crm, "crm_account_id", "left")
        .join(current_owner, "crm_account_id", "left")
        .select(
            F.col("customer_no").alias("customer_id"), "crm_account_id",
            F.col("e.name").alias("customer_name"),
            F.col("e.customer_group").alias("customer_type"),
            type_norm.alias("crm_customer_type"),
            F.col("c.tier").alias("tier"), F.col("c.region").alias("region"),
            F.col("e.country").alias("country"), F.col("e.sales_org").alias("sales_org"),
            F.col("e.parent_group_no").alias("parent_group_no"),
            F.expr("try_cast(regexp_extract(e.payment_terms, '([0-9]+)', 1) AS INT)").alias("payment_terms_days"),
            (F.col("e.rebate_agreement") == "X").alias("rebate_agreement"),
            parse_date("e.created_on").alias("onboarding_date"),
            "account_manager_id", "xref_method",
            F.col("e._source_file").alias("_source_file"),
            F.col("e._ingested_at").alias("_ingested_at"),
        )
    )


@dp.materialized_view(name=f"{SILVER}.dim_date", comment="Date dimension 2020-2027")
def dim_date():
    return spark.sql("""
      SELECT d AS date, CAST(date_format(d, 'yyyyMMdd') AS INT) AS date_key,
             year(d) AS year, quarter(d) AS quarter, month(d) AS month,
             weekofyear(d) AS iso_week, last_day(d) AS month_end,
             dayofweek(d) NOT IN (1, 7) AS is_working_day
      FROM (SELECT explode(sequence(DATE'2020-01-01', DATE'2027-12-31', INTERVAL 1 DAY)) AS d)
    """)


# ---- facts ----

@dp.temporary_view()
def _silver_fact_sales_order_clean():
    dim_customer = spark.read.table(f"{SILVER}.dim_customer")
    raw_so = latest(_b("erp_sales_orders"), ["order_no"])
    so = raw_so.select(
        "order_no", F.col("sold_to").alias("customer_id"),
        parse_date("order_date").alias("order_date"),
        parse_date("requested_delivery_date").alias("requested_delivery_date"),
        "sales_org", "distribution_channel", "currency",
        num("net_value").alias("net_value_eur"), "source_quote_no", "order_status", *LINEAGE,
    )
    return so.where("order_date IS NOT NULL").join(
        dim_customer.select("customer_id"), "customer_id", "left_semi"
    )


@dp.materialized_view(name=f"{SILVER}.fact_sales_order", comment="Silver sales orders")
def fact_sales_order():
    return spark.read.table("_silver_fact_sales_order_clean")


@dp.materialized_view(name=f"{SILVER}.fact_sales_order_line", comment="Silver sales order lines")
def fact_sales_order_line():
    fact_so = spark.read.table(f"{SILVER}.fact_sales_order")
    lines = latest(
        _b("erp_sales_order_lines").withColumn("material_no", F.trim("material_no")),
        ["order_no", "line_no"],
    ).select(
        "order_no", F.col("line_no").cast("int").alias("line_no"), "material_no", "plant", "batch_no",
        num("quantity").alias("quantity"), "unit",
        num("unit_price_eur").alias("unit_price_eur"),
        num("discount_pct").alias("discount_pct"),
        num("net_value_eur").alias("net_value_eur"), *LINEAGE,
    )
    return lines.join(fact_so.select("order_no"), "order_no", "left_semi")


@dp.materialized_view(name=f"{SILVER}.fact_delivery", comment="Silver deliveries with days_late")
def fact_delivery():
    fact_so = spark.read.table(f"{SILVER}.fact_sales_order")
    dl = latest(_b("logistics_deliveries"), ["delivery_no"]).select(
        "delivery_no", "order_no", F.col("ship_to").alias("customer_id"), "shipping_plant",
        parse_date("promised_date").alias("promised_date"),
        parse_date("actual_delivery_date").alias("actual_delivery_date"),
        F.col("lines_ordered").cast("int").alias("lines_ordered"),
        F.col("lines_delivered").cast("int").alias("lines_delivered"),
        (F.col("in_full_flag") == "Y").alias("in_full"), "carrier", "status", *LINEAGE,
    )
    dl = dl.withColumn(
        "days_late",
        F.when(
            F.col("actual_delivery_date").isNotNull(),
            F.greatest(F.lit(0), F.datediff("actual_delivery_date", "promised_date")),
        ),
    )
    return dl.join(fact_so.select("order_no"), "order_no", "left_semi")


@dp.materialized_view(name=f"{SILVER}.fact_invoice", comment="Silver invoices with paid_date")
def fact_invoice():
    pay = (
        _b("erp_payments")
        .groupBy("invoice_no")
        .agg(
            F.min(parse_date("payment_date")).alias("paid_date"),
            F.sum(num("amount")).alias("paid_amount_eur"),
        )
    )
    inv = latest(_b("erp_invoices"), ["invoice_no"]).select(
        "invoice_no", "order_no", F.col("payer").alias("customer_id"),
        parse_date("invoice_date").alias("invoice_date"),
        parse_date("due_date").alias("due_date"),
        num("amount").alias("amount_eur"), "currency", *LINEAGE,
    )
    return inv.join(pay, "invoice_no", "left").withColumn(
        "days_paid_after_due", F.datediff("paid_date", "due_date")
    )


@dp.materialized_view(name=f"{SILVER}.fact_quote", comment="Silver quotes")
def fact_quote():
    crm_to_cust = (
        spark.read.table(f"{SILVER}.dim_customer")
        .where("crm_account_id IS NOT NULL")
        .select("crm_account_id", "customer_id")
    )
    return (
        latest(_b("crm_quotes"), ["quote_no"])
        .join(crm_to_cust, "crm_account_id", "inner")
        .select(
            "quote_no", "customer_id", "crm_account_id",
            parse_date("quote_date").alias("quote_date"), "division_code",
            num("quote_value_eur").alias("quote_value_eur"), "status", "won_order_no",
            parse_date("valid_until").alias("valid_until"), *LINEAGE,
        )
    )


@dp.materialized_view(name=f"{SILVER}.fact_quality_case", comment="Silver quality cases")
def fact_quality_case():
    return latest(_b("quality_cases"), ["case_no"]).select(
        "case_no", F.col("customer_no").alias("customer_id"), "order_no",
        F.trim("material_no").alias("material_no"), "batch_no", "plant",
        parse_date("opened_date").alias("opened_date"),
        parse_date("closed_date").alias("closed_date"),
        "case_type", "severity", "defect_code",
        num("credit_note_eur").alias("credit_note_eur"), *LINEAGE,
    )


@dp.materialized_view(name=f"{SILVER}.fact_service_ticket", comment="Silver service tickets")
def fact_service_ticket():
    crm_to_cust = (
        spark.read.table(f"{SILVER}.dim_customer")
        .where("crm_account_id IS NOT NULL")
        .select("crm_account_id", "customer_id")
    )
    return (
        latest(_b("service_tickets"), ["ticket_no"])
        .join(crm_to_cust, "crm_account_id", "inner")
        .select(
            "ticket_no", "customer_id", "crm_account_id",
            parse_ts("opened_ts").alias("opened_ts"),
            parse_ts("closed_ts").alias("closed_ts"),
            "category", "priority", "channel",
            F.expr("try_cast(csat_score AS INT)").alias("csat_score"), *LINEAGE,
        )
        .withColumn("opened_date", F.to_date("opened_ts"))
    )


@dp.materialized_view(name=f"{SILVER}.fact_crm_interaction", comment="Silver CRM interactions")
def fact_crm_interaction():
    crm_to_cust = (
        spark.read.table(f"{SILVER}.dim_customer")
        .where("crm_account_id IS NOT NULL")
        .select("crm_account_id", "customer_id")
    )
    return (
        latest(_b("crm_interactions"), ["interaction_id"])
        .join(crm_to_cust, "crm_account_id", "inner")
        .select(
            "interaction_id", "customer_id", "crm_account_id",
            F.col("am_id").alias("account_manager_id"),
            parse_date("interaction_date").alias("interaction_date"),
            "interaction_type", "subject", "note_text",
            (F.col("contract_dispute_flag") == "Y").alias("contract_dispute"), *LINEAGE,
        )
    )


@dp.materialized_view(name=f"{SILVER}.fact_price_event", comment="Silver price events")
def fact_price_event():
    return _b("erp_price_events").select(
        "price_event_id", parse_date("effective_date").alias("effective_date"),
        "division_code", "region", num("change_pct").alias("change_pct"), "reason", *LINEAGE,
    )


@dp.materialized_view(name=f"{SILVER}.ext_market_index", comment="Silver market index")
def ext_market_index():
    return _b("ext_market_index").select(
        "country",
        F.to_date(F.concat("month", F.lit("-01"))).alias("month_start"),
        num("construction_index").alias("construction_index"),
        parse_date("published_on").alias("published_on"), *LINEAGE,
    )


@dp.materialized_view(name=f"{SILVER}.quarantine", comment="Orphans and unmatched rows with rule")
def quarantine():
    dim_customer = spark.read.table(f"{SILVER}.dim_customer")
    fact_so = spark.read.table(f"{SILVER}.fact_sales_order")
    xref = spark.read.table(f"{SILVER}.xref_crm_erp_customer")

    crm = latest(_b("crm_accounts"), ["crm_account_id"])
    raw_so = latest(_b("erp_sales_orders"), ["order_no"])
    so_typed = raw_so.select(
        "order_no", F.col("sold_to").alias("customer_id"),
        parse_date("order_date").alias("order_date"),
    )
    lines = latest(
        _b("erp_sales_order_lines").withColumn("material_no", F.trim("material_no")),
        ["order_no", "line_no"],
    )
    dl = latest(_b("logistics_deliveries"), ["delivery_no"])

    parts = [
        _q(
            crm.where(F.col("erp_customer_no").isNull()).join(
                xref.select("crm_account_id"), "crm_account_id", "left_anti"
            ),
            "crm_accounts",
            "crm_account_id",
            "no ERP match (cross-reference missing, name not unique)",
        ),
        _q(
            raw_so.join(so_typed.where("order_date IS NULL").select("order_no"), "order_no"),
            "erp_sales_orders",
            "order_no",
            "unparsable order_date",
        ),
        _q(
            so_typed.join(dim_customer.select("customer_id"), "customer_id", "left_anti"),
            "erp_sales_orders",
            "order_no",
            "unknown customer",
        ),
        _q(
            lines.join(fact_so.select("order_no"), "order_no", "left_anti"),
            "erp_sales_order_lines",
            "order_no",
            "order not in silver",
        ),
        _q(
            dl.join(fact_so.select("order_no"), "order_no", "left_anti"),
            "logistics_deliveries",
            "delivery_no",
            "orphan: order not found",
        ),
    ]
    return reduce(lambda a, b: a.unionByName(b, allowMissingColumns=True), parts)
