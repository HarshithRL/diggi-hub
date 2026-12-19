"""Shared Northvale medallion catalog — pure Python, safe for pytest (no Spark)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

DEFAULT_LANDING_ROOT = "/Volumes/harshith_r/bronze/landing/northvale/bronze"
DEFAULT_MANIFEST_PATH = "/Volumes/harshith_r/bronze/landing/northvale/_manifest.json"
DEFAULT_SILVER_SCHEMA = "silver"

# source_system, entity (folder), bronze table name, business keys
BRONZE_SOURCES: list[tuple[str, str, str, list[str]]] = [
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

# From northvale/_manifest.json (seed 20261219 / generator 1.0.0)
EXPECTED_ROW_COUNTS: dict[str, int] = {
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

SILVER_TABLES = [
    "dim_plant",
    "dim_product",
    "dim_account_manager",
    "dim_account_owner_history",
    "xref_crm_erp_customer",
    "dim_customer",
    "dim_date",
    "fact_sales_order",
    "fact_sales_order_line",
    "fact_delivery",
    "fact_invoice",
    "fact_quote",
    "fact_quality_case",
    "fact_service_ticket",
    "fact_crm_interaction",
    "fact_price_event",
    "ext_market_index",
    "quarantine",
]

DQ_TABLES = [
    "dq_file_manifest",
    "dq_source_summary",
    "dq_file_quality",
    "dq_column_profile",
    "dq_key_duplicates",
]


def landing_path(system: str, entity: str, landing_root: str = DEFAULT_LANDING_ROOT) -> str:
    return f"{landing_root.rstrip('/')}/{system}/{entity}/"


def bronze_table_name(system: str, entity: str) -> str:
    return f"{system}_{entity}"


def expectation_map(keys: list[str]) -> dict[str, str]:
    return {f"{k}_not_null": f"`{k}` IS NOT NULL" for k in keys}


def summary_status(rows_landed: int, expected_rows: Optional[int]) -> str:
    if expected_rows is None:
        return "NO_EXPECTED"
    if rows_landed == expected_rows:
        return "PASS"
    if rows_landed > expected_rows:
        return "OVER"
    return "UNDER"


def file_quality_status(row_count: int, rescued_row_count: int, null_key_row_count: int) -> str:
    if row_count == 0:
        return "EMPTY"
    if rescued_row_count > 0:
        return "RESCUED_ROWS"
    if null_key_row_count > 0:
        return "NULL_KEYS"
    return "OK"


def parse_date_str(value: Optional[str]) -> Optional[date]:
    """Mirror silver parse_date formats: ISO, dd.MM.yyyy, MM/dd/yyyy."""
    if value is None:
        return None
    c = value.strip()
    if not c:
        return None
    for fmt, size in (("yyyy-MM-dd", 10),):
        pass
    try:
        if len(c) >= 10 and c[4] == "-" and c[7] == "-":
            return datetime.strptime(c[:10], "%Y-%m-%d").date()
        if len(c) == 10 and c[2] == "." and c[5] == ".":
            return datetime.strptime(c, "%d.%m.%Y").date()
        if len(c) >= 10 and c[2] == "/" and c[5] == "/":
            return datetime.strptime(c[:10], "%m/%d/%Y").date()
    except ValueError:
        return None
    return None


def parse_ts_str(value: Optional[str]) -> Optional[datetime]:
    if value is None:
        return None
    c = value.strip()
    if not c:
        return None
    try:
        if "T" in c and len(c) >= 19:
            return datetime.strptime(c[:19], "%Y-%m-%dT%H:%M:%S")
        if len(c) == 16 and c[2] == "/" and c[5] == "/":
            return datetime.strptime(c, "%m/%d/%Y %H:%M")
        if len(c) == 10 and c[4] == "-":
            return datetime.strptime(c, "%Y-%m-%d")
    except ValueError:
        return None
    return None


def normalize_number_str(value: Optional[str]) -> Optional[float]:
    if value is None:
        return None
    c = value.strip().replace(",", ".")
    if not c:
        return None
    try:
        return float(c)
    except ValueError:
        return None
