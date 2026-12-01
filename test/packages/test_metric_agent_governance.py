"""Live warehouse smoke for automation_d.silver.metric_agent_governance.

Allowlist and KPI queries mirror the copilot-dashboard Lakeview datasets that
read this metric view (ds_intro_kpis, ds_add_adoption_utilization,
ds_add_gov_health, ds_add_gov_lifecycle, ds_add_gov_risk_category).

Requires DATABRICKS_CONFIG_PROFILE and DATABRICKS_WAREHOUSE_ID. Skips otherwise.
"""

from __future__ import annotations

import os

import pytest

from platform_databricks import MetricView, metric_views, require_local_profile
from platform_databricks.metric_query import WAREHOUSE_ENV

VIEW_NAME = "automation_d.silver.metric_agent_governance"

MEASURES = {
    "total_agent_count": "total_agent_count",
    "valid_agent_count": "valid_agent_count",
    "maker_count": "maker_count",
    "no_auth_count": "no_auth_count",
    "used_agent_count": "used_agent_count",
    "dormant_agent_count": "dormant_agent_count",
    "created_last_30d": "created_last_30d",
    "published_agent_count": "published_agent_count",
    "draft_valid_agent_count": "draft_valid_agent_count",
    "unpublished_agent_count": "unpublished_agent_count",
    "unpublished_studio_count": "unpublished_studio_count",
    "orphan_agent_count": "orphan_agent_count",
    "unmanaged_env_agent_count": "unmanaged_env_agent_count",
    "at_risk_agent_count": "at_risk_agent_count",
}

DIMENSIONS = {
    "platform": "platform",
    "agent_category": "agent_category",
    "status": "status",
    "owner": "owner",
    "maker_country": "maker_country",
    "maker_function": "maker_function",
    "maker_job": "maker_job",
    "maker_company": "maker_company",
    "created_by": "created_by",
    "orchestration": "orchestration",
    "model": "model",
    "environment_type": "environment_type",
    "environment_region": "environment_region",
    "is_managed": "is_managed",
    "usage_status": "usage_status",
    "created_year": "created_year",
    "created_month": "created_month",
}

pytestmark = pytest.mark.skipif(
    not (os.environ.get("DATABRICKS_CONFIG_PROFILE") or "").strip()
    or not (os.environ.get(WAREHOUSE_ENV) or "").strip(),
    reason=f"Set DATABRICKS_CONFIG_PROFILE and {WAREHOUSE_ENV} for live warehouse tests.",
)


@pytest.fixture(scope="module")
def client():
    require_local_profile()
    return metric_views({"app": "sp"}, timeout_seconds=50)


@pytest.fixture(scope="module")
def view():
    return MetricView(name=VIEW_NAME, measures=MEASURES, dimensions=DIMENSIONS)


def _assert_kpi_row(result, measure_names):
    assert result.rows, "expected at least one row"
    assert len(result.rows) == 1
    row = result.rows[0]
    assert set(row) == set(measure_names)
    for name in measure_names:
        value = row[name]
        assert value is None or isinstance(value, (int, float)), f"{name}={value!r}"


def test_intro_kpis(client, view):
    # ds_intro_kpis: Total Agent Count uses valid_agent_count, not total_agent_count.
    measures = ["valid_agent_count", "maker_count"]
    result = client.query(view, measures=measures)
    _assert_kpi_row(result, measures)


def test_adoption_utilization(client, view):
    measures = ["used_agent_count", "dormant_agent_count"]
    result = client.query(view, measures=measures)
    _assert_kpi_row(result, measures)


def test_gov_health(client, view):
    measures = [
        "valid_agent_count",
        "at_risk_agent_count",
        "total_agent_count",
        "dormant_agent_count",
    ]
    result = client.query(view, measures=measures)
    _assert_kpi_row(result, measures)
    row = result.rows[0]
    total = row["total_agent_count"]
    valid = row["valid_agent_count"]
    if total:
        risk_rate = 100.0 * row["at_risk_agent_count"] / total
        assert risk_rate >= 0
    if valid:
        dormant_rate = 100.0 * row["dormant_agent_count"] / valid
        assert dormant_rate >= 0


def test_gov_lifecycle(client, view):
    measures = ["valid_agent_count", "published_agent_count", "used_agent_count"]
    result = client.query(view, measures=measures)
    _assert_kpi_row(result, measures)


def test_gov_risk_category(client, view):
    measures = ["no_auth_count", "orphan_agent_count", "unmanaged_env_agent_count"]
    result = client.query(view, measures=measures)
    _assert_kpi_row(result, measures)


def test_by_platform(client, view):
    measures = ["valid_agent_count"]
    result = client.query(view, measures=measures, dimensions=["platform"])
    assert result.rows
    for row in result.rows:
        assert set(row) == {"platform", "valid_agent_count"}
        assert row["valid_agent_count"] is None or isinstance(
            row["valid_agent_count"], (int, float)
        )


def test_all_measures_kpi(client, view):
    measures = list(MEASURES)
    result = client.query(view, measures=measures)
    _assert_kpi_row(result, measures)
