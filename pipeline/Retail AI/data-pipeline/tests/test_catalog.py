"""Unit tests for Northvale pipeline catalog (no Spark required)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from northvale_catalog import (
    BRONZE_SOURCES,
    DQ_TABLES,
    EXPECTED_ROW_COUNTS,
    SILVER_TABLES,
    TABLE_NAMES,
    bronze_table_name,
    expectation_map,
    file_quality_status,
    landing_path,
    normalize_number_str,
    parse_date_str,
    parse_ts_str,
    summary_status,
)

ROOT = Path(__file__).resolve().parents[1]


def test_seventeen_bronze_sources():
    assert len(BRONZE_SOURCES) == 17
    assert len(TABLE_NAMES) == 17


def test_bronze_table_names_match_system_entity():
    for system, entity, table, keys in BRONZE_SOURCES:
        assert table == bronze_table_name(system, entity)
        assert keys, f"{table} must declare business keys"
        assert len(set(keys)) == len(keys)


def test_expected_counts_cover_every_bronze_table():
    assert set(EXPECTED_ROW_COUNTS) == set(TABLE_NAMES)
    assert all(v > 0 for v in EXPECTED_ROW_COUNTS.values())
    assert EXPECTED_ROW_COUNTS["erp_customers"] == 2400
    assert EXPECTED_ROW_COUNTS["erp_plants"] == 9


def test_landing_path_shape():
    assert (
        landing_path("erp", "sales_orders")
        == "/Volumes/harshith_r/bronze/landing/northvale/bronze/erp/sales_orders/"
    )
    assert landing_path("crm", "quotes", "/tmp/landing/") == "/tmp/landing/crm/quotes/"


def test_expectation_map():
    assert expectation_map(["order_no", "line_no"]) == {
        "order_no_not_null": "`order_no` IS NOT NULL",
        "line_no_not_null": "`line_no` IS NOT NULL",
    }


@pytest.mark.parametrize(
    "landed,expected,status",
    [
        (100, 100, "PASS"),
        (101, 100, "OVER"),
        (99, 100, "UNDER"),
        (50, None, "NO_EXPECTED"),
    ],
)
def test_summary_status(landed, expected, status):
    assert summary_status(landed, expected) == status


@pytest.mark.parametrize(
    "rows,rescued,null_keys,status",
    [
        (0, 0, 0, "EMPTY"),
        (10, 1, 0, "RESCUED_ROWS"),
        (10, 0, 2, "NULL_KEYS"),
        (10, 0, 0, "OK"),
    ],
)
def test_file_quality_status(rows, rescued, null_keys, status):
    assert file_quality_status(rows, rescued, null_keys) == status


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("2024-03-05", __import__("datetime").date(2024, 3, 5)),
        ("05.03.2024", __import__("datetime").date(2024, 3, 5)),
        ("03/05/2024 12:30", __import__("datetime").date(2024, 3, 5)),
        ("03/05/2024", __import__("datetime").date(2024, 3, 5)),
        ("", None),
        (None, None),
        ("not-a-date", None),
    ],
)
def test_parse_date_str(raw, expected):
    assert parse_date_str(raw) == expected


@pytest.mark.parametrize(
    "raw,year,month,day,hour,minute",
    [
        ("2025-01-20T10:51:00Z", 2025, 1, 20, 10, 51),
        ("03/05/2024 12:30", 2024, 3, 5, 12, 30),
        ("2024-03-05", 2024, 3, 5, 0, 0),
    ],
)
def test_parse_ts_str(raw, year, month, day, hour, minute):
    ts = parse_ts_str(raw)
    assert ts is not None
    assert (ts.year, ts.month, ts.day, ts.hour, ts.minute) == (year, month, day, hour, minute)


def test_normalize_number_str():
    assert normalize_number_str("1234,56") == pytest.approx(1234.56)
    assert normalize_number_str("99.5") == pytest.approx(99.5)
    assert normalize_number_str("") is None
    assert normalize_number_str("x") is None


def test_silver_and_dq_inventory():
    assert "quarantine" in SILVER_TABLES
    assert "dim_customer" in SILVER_TABLES
    assert set(DQ_TABLES) == {
        "dq_file_manifest",
        "dq_source_summary",
        "dq_file_quality",
        "dq_column_profile",
        "dq_key_duplicates",
    }


def test_pipeline_modules_are_valid_python():
    for rel in (
        "northvale_catalog.py",
        "bronze/ingest.py",
        "dq/quality_tables.py",
        "silver/transform.py",
    ):
        src = (ROOT / rel).read_text(encoding="utf-8")
        ast.parse(src)


def test_no_legacy_dlt_imports():
    for rel in ("bronze/ingest.py", "dq/quality_tables.py", "silver/transform.py"):
        src = (ROOT / rel).read_text(encoding="utf-8")
        assert "import dlt" not in src
        assert "from dlt" not in src
        assert "from pyspark import pipelines as dp" in src
