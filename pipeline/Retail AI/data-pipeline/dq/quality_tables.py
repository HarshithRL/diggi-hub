# Data quality + ingest manifest tables for Northvale bronze
# Self-contained (SDP isolates modules — no cross-file imports).

from functools import reduce

from pyspark import pipelines as dp
from pyspark.sql import DataFrame, functions as F

MANIFEST_PATH = spark.conf.get(
    "generator_manifest_path",
    "/Volumes/harshith_r/bronze/landing/northvale/_manifest.json",
)

BRONZE_SOURCES = [
    ("erp", "customers", "erp_customers", ["customer_no"]),
    ("erp", "products", "erp_products", ["material_no"]),
    ("erp", "plants", "erp_plants", ["plant_code"]),
    ("erp", "price_events", "erp_price_events", ["price_event_id"]),
    ("erp", "sales_orders", "erp_sales_orders", ["order_no"]),
    ("erp", "sales_order_lines", "erp_sales_order_lines", ["order_no", "line_no"]),
    ("erp", "invoices", "erp_invoices", ["invoice_no"]),
    ("erp", "payments", "erp_payments", ["payment_id"]),
    ("crm", "accounts", "crm_accounts", ["crm_account_id"]),
    ("crm", "users", "crm_users", ["am_id"]),
    ("crm", "account_owner_history", "crm_account_owner_history", ["crm_account_id", "am_id", "valid_from"]),
    ("crm", "interactions", "crm_interactions", ["interaction_id"]),
    ("crm", "quotes", "crm_quotes", ["quote_no"]),
    ("logistics", "deliveries", "logistics_deliveries", ["delivery_no"]),
    ("quality", "cases", "quality_cases", ["case_no"]),
    ("service", "tickets", "service_tickets", ["ticket_no"]),
    ("ext", "market_index", "ext_market_index", ["country", "month"]),
]
TABLE_NAMES = [t for _, _, t, _ in BRONZE_SOURCES]
EXPECTED_ROW_COUNTS = {
    "erp_sales_orders": 445373,
    "erp_sales_order_lines": 1393029,
    "erp_invoices": 434515,
    "erp_payments": 425327,
    "crm_interactions": 82181,
    "crm_quotes": 324193,
    "logistics_deliveries": 971528,
    "quality_cases": 6618,
    "service_tickets": 34881,
    "erp_customers": 2400,
    "crm_accounts": 2400,
    "crm_users": 63,
    "crm_account_owner_history": 2537,
    "erp_products": 192,
    "erp_plants": 9,
    "erp_price_events": 134,
    "ext_market_index": 994,
}


def _union_all(frames: list[DataFrame]) -> DataFrame:
    return reduce(lambda a, b: a.unionByName(b, allowMissingColumns=True), frames)


@dp.materialized_view(
    name="dq_file_manifest",
    comment="One row per landed CSV: source, entity, file name, row count, ingest time",
)
def dq_file_manifest():
    parts = []
    for system, entity, table, _ in BRONZE_SOURCES:
        df = (
            spark.read.table(table)
            .groupBy("_landing_system", "_landing_entity", "_source_file", "_file_name")
            .agg(
                F.count(F.lit(1)).alias("row_count"),
                F.min("_ingested_at").alias("first_ingested_at"),
                F.max("_ingested_at").alias("last_ingested_at"),
            )
            .withColumn("bronze_table", F.lit(table))
            .withColumn("source_system", F.col("_landing_system"))
            .withColumn("entity", F.col("_landing_entity"))
            .withColumn("file_name", F.col("_file_name"))
            .withColumn("file_path", F.col("_source_file"))
            .withColumn("profiled_at", F.current_timestamp())
            .select(
                "source_system",
                "entity",
                "bronze_table",
                "file_name",
                "file_path",
                "row_count",
                "first_ingested_at",
                "last_ingested_at",
                "profiled_at",
            )
        )
        parts.append(df)
    return _union_all(parts)


@dp.materialized_view(
    name="_dq_expected_row_counts",
    comment="Expected row counts from generator _manifest.json (private)",
    private=True,
)
def _dq_expected_row_counts():
    rows = [(t, EXPECTED_ROW_COUNTS[t]) for t in TABLE_NAMES]
    return (
        spark.createDataFrame(rows, "bronze_table STRING, expected_rows LONG")
        .withColumn("generator", F.lit("northvale_bronze_generator"))
        .withColumn("manifest_path", F.lit(MANIFEST_PATH))
    )


@dp.materialized_view(
    name="dq_source_summary",
    comment="Per source × entity × run: files, rows landed vs generator expected, pass/fail",
)
def dq_source_summary():
    actual = (
        spark.read.table("dq_file_manifest")
        .groupBy("source_system", "entity", "bronze_table")
        .agg(
            F.countDistinct("file_path").alias("file_count"),
            F.sum("row_count").alias("rows_landed"),
            F.min("first_ingested_at").alias("first_ingested_at"),
            F.max("last_ingested_at").alias("last_ingested_at"),
        )
    )
    expected = spark.read.table("_dq_expected_row_counts")
    return (
        actual.join(expected, "bronze_table", "left")
        .withColumn(
            "row_delta",
            F.col("rows_landed") - F.coalesce(F.col("expected_rows"), F.lit(0)),
        )
        .withColumn(
            "status",
            F.when(F.col("expected_rows").isNull(), F.lit("NO_EXPECTED"))
            .when(F.col("rows_landed") == F.col("expected_rows"), F.lit("PASS"))
            .when(F.col("rows_landed") > F.col("expected_rows"), F.lit("OVER"))
            .otherwise(F.lit("UNDER")),
        )
        .withColumn("summarised_at", F.current_timestamp())
        .select(
            "source_system",
            "entity",
            "bronze_table",
            "file_count",
            "rows_landed",
            "expected_rows",
            "row_delta",
            "status",
            "generator",
            "manifest_path",
            "first_ingested_at",
            "last_ingested_at",
            "summarised_at",
        )
    )


@dp.materialized_view(
    name="dq_file_quality",
    comment="Per-file quality: rescued rows, null business-key rate, empty-file flag",
)
def dq_file_quality():
    parts = []
    for system, entity, table, keys in BRONZE_SOURCES:
        df = spark.read.table(table)
        key_null = None
        for k in keys:
            cond = F.col(k).isNull() | (F.trim(F.col(k)) == "")
            key_null = cond if key_null is None else (key_null | cond)

        rescued_col = "_rescued_data" if "_rescued_data" in df.columns else None
        rescued_expr = (
            F.sum(F.when(F.col(rescued_col).isNotNull(), 1).otherwise(0))
            if rescued_col
            else F.lit(0)
        )

        part = (
            df.groupBy("_landing_system", "_landing_entity", "_source_file", "_file_name")
            .agg(
                F.count(F.lit(1)).alias("row_count"),
                rescued_expr.alias("rescued_row_count"),
                F.sum(F.when(key_null, 1).otherwise(0)).alias("null_key_row_count"),
            )
            .withColumn("source_system", F.col("_landing_system"))
            .withColumn("entity", F.col("_landing_entity"))
            .withColumn("bronze_table", F.lit(table))
            .withColumn("file_name", F.col("_file_name"))
            .withColumn("file_path", F.col("_source_file"))
            .withColumn("business_keys", F.lit(",".join(keys)))
            .withColumn(
                "null_key_rate",
                F.when(F.col("row_count") == 0, F.lit(None).cast("double")).otherwise(
                    F.col("null_key_row_count") / F.col("row_count")
                ),
            )
            .withColumn("is_empty", F.col("row_count") == 0)
            .withColumn(
                "quality_status",
                F.when(F.col("row_count") == 0, F.lit("EMPTY"))
                .when(F.col("rescued_row_count") > 0, F.lit("RESCUED_ROWS"))
                .when(F.col("null_key_row_count") > 0, F.lit("NULL_KEYS"))
                .otherwise(F.lit("OK")),
            )
            .withColumn("checked_at", F.current_timestamp())
            .select(
                "source_system",
                "entity",
                "bronze_table",
                "file_name",
                "file_path",
                "business_keys",
                "row_count",
                "rescued_row_count",
                "null_key_row_count",
                "null_key_rate",
                "is_empty",
                "quality_status",
                "checked_at",
            )
        )
        parts.append(part)
    return _union_all(parts)


@dp.materialized_view(
    name="dq_column_profile",
    comment="Per source × entity × column: null rate and non-null count (bronze strings)",
)
def dq_column_profile():
    parts = []
    for system, entity, table, _ in BRONZE_SOURCES:
        df = spark.read.table(table)
        meta = {
            "_landing_system",
            "_landing_entity",
            "_source_file",
            "_file_name",
            "_ingested_at",
            "_rescued_data",
            "_source_system",
            "_extract_ts",
        }
        data_cols = [c for c in df.columns if c not in meta]
        if not data_cols:
            continue
        n = F.count(F.lit(1))
        aggs = [n.alias("row_count")]
        for c in data_cols:
            aggs.append(
                F.sum(
                    F.when(F.col(c).isNull() | (F.trim(F.col(c)) == ""), 1).otherwise(0)
                ).alias(f"__null__{c}")
            )
        rolled = df.agg(*aggs)
        stack_pairs = ", ".join(
            [f"'{c}', CAST(`__null__{c}` AS BIGINT)" for c in data_cols]
        )
        part = (
            rolled.selectExpr(
                "row_count",
                f"stack({len(data_cols)}, {stack_pairs}) AS (column_name, null_count)",
            )
            .withColumn("source_system", F.lit(system))
            .withColumn("entity", F.lit(entity))
            .withColumn("bronze_table", F.lit(table))
            .withColumn(
                "null_rate",
                F.when(F.col("row_count") == 0, F.lit(None).cast("double")).otherwise(
                    F.col("null_count") / F.col("row_count")
                ),
            )
            .withColumn("non_null_count", F.col("row_count") - F.col("null_count"))
            .withColumn("profiled_at", F.current_timestamp())
            .select(
                "source_system",
                "entity",
                "bronze_table",
                "column_name",
                "row_count",
                "null_count",
                "non_null_count",
                "null_rate",
                "profiled_at",
            )
        )
        parts.append(part)
    return _union_all(parts)


@dp.materialized_view(
    name="dq_key_duplicates",
    comment="Business-key duplicate counts per bronze table (pre-silver dedupe evidence)",
)
def dq_key_duplicates():
    parts = []
    for system, entity, table, keys in BRONZE_SOURCES:
        df = spark.read.table(table)
        key_exprs = [F.coalesce(F.col(k).cast("string"), F.lit("__NULL__")) for k in keys]
        keyed = df.groupBy(*keys).agg(F.count(F.lit(1)).alias("occurrences"))
        dupe_groups = keyed.where(F.col("occurrences") > 1).agg(
            F.count(F.lit(1)).alias("duplicate_key_groups")
        )
        part = (
            df.agg(
                F.count(F.lit(1)).alias("total_rows"),
                F.countDistinct(*key_exprs).alias("distinct_key_combos"),
            )
            .crossJoin(dupe_groups)
            .withColumn("source_system", F.lit(system))
            .withColumn("entity", F.lit(entity))
            .withColumn("bronze_table", F.lit(table))
            .withColumn("business_keys", F.lit(",".join(keys)))
            .withColumn(
                "duplicate_row_estimate",
                F.col("total_rows") - F.col("distinct_key_combos"),
            )
            .withColumn(
                "has_duplicates",
                F.col("total_rows") > F.col("distinct_key_combos"),
            )
            .withColumn("checked_at", F.current_timestamp())
            .select(
                "source_system",
                "entity",
                "bronze_table",
                "business_keys",
                "total_rows",
                "distinct_key_combos",
                "duplicate_key_groups",
                "duplicate_row_estimate",
                "has_duplicates",
                "checked_at",
            )
        )
        parts.append(part)
    return _union_all(parts)
