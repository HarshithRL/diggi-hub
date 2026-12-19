# Northvale bronze ingest — Auto Loader from landing volume
# Path layout: {landing}/{source_system}/{entity}/*.csv
# Self-contained (SDP isolates modules — no cross-file imports).

from pyspark import pipelines as dp
from pyspark.sql import functions as F

LANDING = spark.conf.get(
    "landing_root",
    "/Volumes/harshith_r/bronze/landing/northvale/bronze",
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


def _register_bronze(system: str, entity: str, table_name: str, keys: list) -> None:
    path = f"{LANDING.rstrip('/')}/{system}/{entity}/"
    expects = {f"{k}_not_null": f"`{k}` IS NOT NULL" for k in keys}

    @dp.table(
        name=table_name,
        comment=f"Bronze {system}/{entity} as received from landing CSV",
        table_properties={
            "layer": "bronze",
            "source_system": system,
            "entity": entity,
            "business_keys": ",".join(keys),
        },
    )
    @dp.expect_all(expects)
    def _bronze():
        return (
            spark.readStream.format("cloudFiles")
            .option("cloudFiles.format", "csv")
            .option("header", "true")
            .option("escape", '"')
            .option("cloudFiles.inferColumnTypes", "false")
            .option("cloudFiles.schemaEvolutionMode", "addNewColumns")
            .option("rescuedDataColumn", "_rescued_data")
            .load(path)
            .withColumn("_landing_system", F.lit(system))
            .withColumn("_landing_entity", F.lit(entity))
            .withColumn("_source_file", F.col("_metadata.file_path"))
            .withColumn("_file_name", F.element_at(F.split(F.col("_metadata.file_path"), "/"), -1))
            .withColumn("_ingested_at", F.current_timestamp())
        )


for _system, _entity, _table, _keys in BRONZE_SOURCES:
    _register_bronze(_system, _entity, _table, _keys)
