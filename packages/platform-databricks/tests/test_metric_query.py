"""Metric view query tests with a fake statement API. No network."""

from types import SimpleNamespace

import pytest
from databricks.sdk.errors import PermissionDenied
from databricks.sdk.service.sql import StatementState

import platform_databricks.metric_query as mv
from platform_databricks import (
    AuthError,
    MetricConfigError,
    MetricQueryError,
    MetricView,
    metric_views,
)

SECRET = "eyJ-super-secret-token"
WAREHOUSE = "7181820732839861"
VIEW_NAME = "main.sales.orders_metrics"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in ("DATABRICKS_WAREHOUSE_ID", "DATABRICKS_APP_PORT", "DATABRICKS_HOST"):
        monkeypatch.delenv(name, raising=False)


def ok(rows, columns=(("month", "DATE"), ("revenue", "DOUBLE")), chunks=1, truncated=False,
       state=StatementState.SUCCEEDED, error=None, statement_id="st1"):
    cols = [SimpleNamespace(name=n, type_name=t) for n, t in columns]
    return SimpleNamespace(
        statement_id=statement_id,
        status=SimpleNamespace(state=state, error=error),
        manifest=SimpleNamespace(
            schema=SimpleNamespace(columns=cols), total_chunk_count=chunks, truncated=truncated
        ),
        result=SimpleNamespace(data_array=rows),
    )


class FakeStatements:
    def __init__(self, responses=()):
        self.responses = list(responses)
        self.executed = []
        self.cancelled = []
        self.chunks = {}
        self.error = None

    def execute_statement(self, **kwargs):
        self.executed.append(kwargs)
        if self.error:
            raise self.error
        return self.responses.pop(0)

    def get_statement_result_chunk_n(self, statement_id, chunk_index):
        return self.chunks[chunk_index]

    def cancel_execution(self, statement_id):
        self.cancelled.append(statement_id)


@pytest.fixture
def statements():
    return FakeStatements()


@pytest.fixture
def fake(monkeypatch, statements):
    client = SimpleNamespace(statement_execution=statements)
    monkeypatch.setattr(mv, "client_for", lambda kind, token: client)
    monkeypatch.setenv("DATABRICKS_WAREHOUSE_ID", WAREHOUSE)
    return client


def make_view():
    return MetricView(
        name=VIEW_NAME,
        measures={"revenue": "total_revenue", "orders": "order_count"},
        dimensions={"month": "order_month", "region": "region", "channel": "Sales Channel"},
        date_dimensions={"month"},
    )


def only_sql(statements):
    return statements.executed[-1]["statement"]


# --- auth and config ---------------------------------------------------------------


@pytest.mark.parametrize("auth", ["sp", {}, {"app": "other"}, {"user": ""}, {"user": None},
                                  {"app": "sp", "user": SECRET}])
def test_bad_auth_is_rejected_without_echoing_secret(auth, monkeypatch):
    monkeypatch.setenv("DATABRICKS_WAREHOUSE_ID", WAREHOUSE)
    with pytest.raises(AuthError) as info:
        metric_views(auth)
    assert SECRET not in str(info.value)


def test_warehouse_is_required(monkeypatch):
    with pytest.raises(MetricConfigError, match="DATABRICKS_WAREHOUSE_ID"):
        metric_views({"app": "sp"})


def test_argument_beats_environment_for_warehouse(fake, monkeypatch):
    monkeypatch.setenv("DATABRICKS_WAREHOUSE_ID", "env-wh")
    client = metric_views({"app": "sp"}, warehouse_id="arg-wh")
    assert client._warehouse_id == "arg-wh"


@pytest.mark.parametrize("timeout", [0, 4, 51, "30"])
def test_timeout_outside_sdk_range_is_rejected(timeout, monkeypatch):
    monkeypatch.setenv("DATABRICKS_WAREHOUSE_ID", WAREHOUSE)
    with pytest.raises(MetricConfigError):
        metric_views({"app": "sp"}, timeout_seconds=timeout)


def test_user_auth_passes_forwarded_token_to_client_builder(monkeypatch):
    seen = {}

    def fake_client_for(kind, token):
        seen.update(kind=kind, token=token)
        return SimpleNamespace(statement_execution=FakeStatements())

    monkeypatch.setattr(mv, "client_for", fake_client_for)
    monkeypatch.setenv("DATABRICKS_WAREHOUSE_ID", WAREHOUSE)

    metric_views({"user": SECRET})

    assert seen == {"kind": "user", "token": SECRET}


def test_repr_has_no_token(fake, monkeypatch):
    client = metric_views({"user": SECRET})
    assert SECRET not in repr(client)
    assert WAREHOUSE in repr(client)


# --- view definitions ----------------------------------------------------------------


@pytest.mark.parametrize("name", ["orders", "a.b", "main.sales.x; DROP TABLE y", "a.b.c.d"])
def test_view_name_must_be_three_plain_parts(name):
    with pytest.raises(MetricConfigError):
        MetricView(name=name, measures={"revenue": "total_revenue"}, dimensions={})


@pytest.mark.parametrize("api_name", ["Bad Alias", "1st", "drop;table", "x`y"])
def test_api_names_must_be_snake_case(api_name):
    with pytest.raises(MetricConfigError):
        MetricView(name=VIEW_NAME, measures={api_name: "total_revenue"}, dimensions={})


def test_date_dimension_must_be_a_dimension():
    with pytest.raises(MetricConfigError):
        MetricView(name=VIEW_NAME, measures={"revenue": "r"}, dimensions={}, date_dimensions={"month"})


# --- SQL building -----------------------------------------------------------------


def test_kpi_query_has_no_group_by(fake, statements):
    statements.responses.append(ok([[1.0, 2]], columns=(("revenue", "DOUBLE"), ("orders", "LONG"))))
    metric_views({"app": "sp"}).query(make_view(), measures=["revenue", "orders"])

    assert only_sql(statements) == (
        "SELECT MEASURE(`total_revenue`) AS `revenue`, MEASURE(`order_count`) AS `orders` "
        "FROM `main`.`sales`.`orders_metrics` LIMIT 10000"
    )
    assert statements.executed[-1].get("parameters") is None


def test_trend_query_groups_and_orders(fake, statements):
    statements.responses.append(ok([]))
    metric_views({"app": "sp"}).query(
        make_view(), measures=["revenue"], dimensions=["month"],
        order_by=[("month", "asc")], limit=1000,
    )

    assert only_sql(statements) == (
        "SELECT `order_month` AS `month`, MEASURE(`total_revenue`) AS `revenue` "
        "FROM `main`.`sales`.`orders_metrics` GROUP BY ALL ORDER BY `month` ASC LIMIT 1000"
    )


def test_names_with_spaces_are_backtick_quoted(fake, statements):
    statements.responses.append(ok([]))
    metric_views({"app": "sp"}).query(make_view(), measures=["revenue"], dimensions=["channel"])

    assert "`Sales Channel` AS `channel`" in only_sql(statements)


def test_filters_go_to_named_parameters_with_date_type(fake, statements):
    statements.responses.append(ok([]))
    metric_views({"app": "sp"}).query(
        make_view(), measures=["revenue"], dimensions=["month"],
        filters={"region": "EMEA", "month": {"between": ["2026-01-01", "2026-06-30"]}},
    )

    sql = only_sql(statements)
    assert "WHERE `region` = :p0 AND `order_month` BETWEEN :p1 AND :p2" in sql
    params = statements.executed[-1]["parameters"]
    assert [(p.name, p.value, p.type) for p in params] == [
        ("p0", "EMEA", None),
        ("p1", "2026-01-01", "DATE"),
        ("p2", "2026-06-30", "DATE"),
    ]


def test_in_gte_and_lte_operators(fake, statements):
    statements.responses.append(ok([]))
    metric_views({"app": "sp"}).query(
        make_view(), measures=["revenue"],
        filters={"region": {"in": ["EMEA", "APAC"]}, "month": {"gte": "2026-01-01"}},
    )
    sql = only_sql(statements)
    assert "`region` IN (:p0, :p1)" in sql
    assert "`order_month` >= :p2" in sql


def test_lte_operator(fake, statements):
    statements.responses.append(ok([]))
    metric_views({"app": "sp"}).query(make_view(), measures=["revenue"], filters={"month": {"lte": "2026-12-31"}})
    assert "`order_month` <= :p0" in only_sql(statements)


def test_boolean_filter_value_is_lowercase(fake, statements):
    statements.responses.append(ok([]))
    metric_views({"app": "sp"}).query(make_view(), measures=["revenue"], filters={"region": True})
    assert statements.executed[-1]["parameters"][0].value == "true"


@pytest.mark.parametrize("filters", [
    {"region": {"in": []}},
    {"region": {"in": "EMEA"}},
    {"month": {"between": ["2026-01-01"]}},
    {"region": {"like": "E%"}},
    {"region": {"eq": "x", "gte": "y"}},
    {"region": None},
    {"region": ["EMEA", "APAC"]},
])
def test_bad_filters_are_rejected(filters, fake):
    with pytest.raises(MetricQueryError):
        metric_views({"app": "sp"}).query(make_view(), measures=["revenue"], filters=filters)


@pytest.mark.parametrize("kwargs", [
    {"measures": ["secret_measure"]},
    {"measures": ["revenue"], "dimensions": ["secret_dim"]},
    {"measures": ["revenue"], "filters": {"secret_dim": "x"}},
    {"measures": ["revenue"], "order_by": [("secret", "asc")]},
    {"measures": ["revenue"], "order_by": [("orders", "asc")]},
    {"measures": ["revenue"], "order_by": [("revenue", "sideways")]},
    {"measures": []},
    {"measures": ["revenue"], "limit": 0},
    {"measures": ["revenue"], "limit": "10"},
])
def test_unknown_or_invalid_names_are_rejected(kwargs, fake):
    with pytest.raises(MetricQueryError):
        metric_views({"app": "sp"}).query(make_view(), **kwargs)


def test_values_never_enter_the_sql_text(fake, statements):
    statements.responses.append(ok([]))
    hostile = "x'; DROP TABLE t; --"
    metric_views({"app": "sp"}).query(make_view(), measures=["revenue"], filters={"region": hostile})
    assert hostile not in only_sql(statements)
    assert statements.executed[-1]["parameters"][0].value == hostile


def test_limit_is_capped_by_max_rows(fake, statements):
    statements.responses.append(ok([]))
    metric_views({"app": "sp"}, max_rows=50).query(make_view(), measures=["revenue"], limit=500)
    assert only_sql(statements).endswith("LIMIT 50")
    assert statements.executed[-1]["row_limit"] == 50


def test_execute_settings(fake, statements):
    statements.responses.append(ok([]))
    metric_views({"app": "sp"}).query(make_view(), measures=["revenue"])
    call = statements.executed[-1]
    assert call["warehouse_id"] == WAREHOUSE
    assert call["wait_timeout"] == "30s"
    assert call["on_wait_timeout"].value == "CANCEL"
    assert call["disposition"].value == "INLINE"
    assert call["format"].value == "JSON_ARRAY"


# --- results ---------------------------------------------------------------------


def test_rows_are_converted_by_column_type(fake, statements):
    statements.responses.append(ok(
        [["2026-01-01", "12.5"], ["2026-02-01", None]],
    ))
    result = metric_views({"app": "sp"}).query(make_view(), measures=["revenue"], dimensions=["month"])

    assert result.columns == ["month", "revenue"]
    assert result.rows == [
        {"month": "2026-01-01", "revenue": 12.5},
        {"month": "2026-02-01", "revenue": None},
    ]
    assert result.truncated is False


@pytest.mark.parametrize(("type_name", "raw", "expected"), [
    ("LONG", "7", 7),
    ("INT", "3", 3),
    ("DECIMAL", "1.5", 1.5),
    ("BOOLEAN", "true", True),
    ("BOOLEAN", "false", False),
    ("STRING", "abc", "abc"),
])
def test_value_conversion_by_type(type_name, raw, expected, fake, statements):
    statements.responses.append(ok([[raw]], columns=(("v", type_name),)))
    result = metric_views({"app": "sp"}).query(make_view(), measures=["revenue"])
    assert result.rows == [{"v": expected}]


@pytest.mark.parametrize("state", [StatementState.FAILED, StatementState.CANCELED, StatementState.CLOSED])
def test_failed_states_raise_a_safe_message(state, fake, statements):
    error = SimpleNamespace(message="[UNRESOLVED_COLUMN] Cannot resolve `total_revenue`")
    statements.responses.append(ok([], state=state, error=error))

    with pytest.raises(MetricQueryError) as info:
        metric_views({"app": "sp"}).query(make_view(), measures=["revenue"])
    assert "UNRESOLVED_COLUMN" in str(info.value)


def test_error_text_with_a_token_marker_is_hidden(fake, statements):
    error = SimpleNamespace(message="failed with Bearer dapi123 in header")
    statements.responses.append(ok([], state=StatementState.FAILED, error=error))

    with pytest.raises(MetricQueryError) as info:
        metric_views({"app": "sp"}).query(make_view(), measures=["revenue"])
    assert "dapi123" not in str(info.value)


def test_timeout_cancels_the_statement(fake, statements):
    statements.responses.append(ok([], state=StatementState.RUNNING, statement_id="slow-1"))

    with pytest.raises(MetricQueryError, match="timed out"):
        metric_views({"app": "sp"}).query(make_view(), measures=["revenue"])
    assert statements.cancelled == ["slow-1"]


def test_permission_denied_becomes_reauthorize(fake, statements):
    statements.error = PermissionDenied("denied")

    with pytest.raises(AuthError, match="Re-authorize"):
        metric_views({"user": SECRET}).query(make_view(), measures=["revenue"])


def test_other_sdk_errors_are_safe_query_errors(fake, statements):
    statements.error = RuntimeError("boom")
    with pytest.raises(MetricQueryError) as info:
        metric_views({"app": "sp"}).query(make_view(), measures=["revenue"])
    assert "boom" in str(info.value)


def test_follows_result_chunks_and_stops_at_max_rows(fake, statements):
    statements.responses.append(ok([["2026-01-01", "1"], ["2026-02-01", "2"]], chunks=3))
    statements.chunks[1] = SimpleNamespace(data_array=[["2026-03-01", "3"], ["2026-04-01", "4"]])
    statements.chunks[2] = SimpleNamespace(data_array=[["2026-05-01", "5"]])

    result = metric_views({"app": "sp"}, max_rows=3).query(make_view(), measures=["revenue"], dimensions=["month"])

    assert len(result.rows) == 3
    assert result.truncated is True


def test_all_chunks_fetched_when_under_the_cap(fake, statements):
    statements.responses.append(ok([["2026-01-01", "1"]], chunks=2))
    statements.chunks[1] = SimpleNamespace(data_array=[["2026-02-01", "2"]])

    result = metric_views({"app": "sp"}).query(make_view(), measures=["revenue"], dimensions=["month"])

    assert [r["revenue"] for r in result.rows] == [1.0, 2.0]
    assert result.truncated is False


def test_sdk_truncated_flag_is_passed_through(fake, statements):
    statements.responses.append(ok([["2026-01-01", "1"]], truncated=True))
    result = metric_views({"app": "sp"}).query(make_view(), measures=["revenue"], dimensions=["month"])
    assert result.truncated is True
