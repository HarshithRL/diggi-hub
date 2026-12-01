"""Query Unity Catalog metric views through a SQL warehouse.

`metric_views(auth)` returns a client. It runs as the signed-in user ({"user": token}) or as the
app's service principal ({"app": "sp"}), so grants, row filters and column masks apply per user.

`MetricView` is the allowlist. Callers name measures and dimensions by api name only. Those names
map to the real names in the metric view, which are backtick-quoted in the SQL. Measures and
dimensions cannot be SQL parameters, so they enter the statement only from the allowlist.
Filter values always go through named parameters.

No token, header or statement value appears in repr or in an error message.
"""

import os
import re
from dataclasses import dataclass

from databricks.sdk.errors import PermissionDenied, Unauthenticated
from databricks.sdk.service.sql import (
    Disposition,
    ExecuteStatementRequestOnWaitTimeout,
    Format,
    StatementParameterListItem,
    StatementState,
)

from platform_databricks._errors import public_sdk_message
from platform_databricks.auth import AccessDenied, parse_auth
from platform_databricks.client import client_for

WAREHOUSE_ENV = "DATABRICKS_WAREHOUSE_ID"
# Warehouse for signed-in users. The app (service principal) always uses WAREHOUSE_ENV.
USER_WAREHOUSE_ENV = "DATABRICKS_USER_WAREHOUSE_ID"
DEFAULT_TIMEOUT_SECONDS = 30
DEFAULT_MAX_ROWS = 10_000

_API_NAME = re.compile(r"^[a-z_][a-z0-9_]*$")
_NAME_PART = re.compile(r"^[A-Za-z0-9_]+$")
FILTER_OPS = frozenset({"eq", "in", "between", "gte", "lte"})
_INT_TYPES = frozenset({"BYTE", "SHORT", "INT", "LONG"})
_FLOAT_TYPES = frozenset({"FLOAT", "DOUBLE", "DECIMAL"})


class MetricConfigError(Exception):
    """A view definition or client setting is wrong. Safe to show."""


class MetricQueryError(Exception):
    """A query request is invalid, or the warehouse rejected or timed out the query. Safe to show."""


@dataclass(frozen=True)
class QueryResult:
    columns: list
    rows: list
    truncated: bool


def _ident(name):
    return "`" + name.replace("`", "``") + "`"


def _checked_map(entries, what):
    if not isinstance(entries, dict) or not entries:
        raise MetricConfigError(f"{what}s must be a non-empty mapping of api name to column name.")
    checked = {}
    for api, source in entries.items():
        if not isinstance(api, str) or not _API_NAME.match(api):
            raise MetricConfigError(f"{what} api name {api!r} must be lowercase snake_case.")
        if not isinstance(source, str) or not source.strip() or "\n" in source:
            raise MetricConfigError(f"{what} {api!r} needs a single-line source name.")
        checked[api] = source
    return checked


class MetricView:
    """One metric view and the api names a caller may use for it."""

    def __init__(self, name, measures, dimensions, date_dimensions=()):
        parts = name.split(".") if isinstance(name, str) else []
        if len(parts) != 3 or not all(_NAME_PART.match(part) for part in parts):
            raise MetricConfigError("The view name must be catalog.schema.view with plain identifiers.")
        self.name = name
        self._quoted = ".".join(_ident(part) for part in parts)
        self._measures = _checked_map(measures, "measure")
        self._dimensions = _checked_map(dimensions, "dimension")
        overlap = set(self._measures) & set(self._dimensions)
        if overlap:
            raise MetricConfigError(f"Names used as both measure and dimension: {sorted(overlap)}")
        self.date_dimensions = frozenset(date_dimensions)
        unknown = self.date_dimensions - set(self._dimensions)
        if unknown:
            raise MetricConfigError(f"date_dimensions not in dimensions: {sorted(unknown)}")

    def measure(self, api):
        if api not in self._measures:
            raise MetricQueryError(f"Unknown measure {api!r}.")
        return self._measures[api]

    def dimension(self, api):
        if api not in self._dimensions:
            raise MetricQueryError(f"Unknown dimension {api!r}.")
        return self._dimensions[api]


def _param_value(value):
    if value is None:
        raise MetricQueryError("Filter values cannot be null.")
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (str, int, float)):
        return str(value)
    raise MetricQueryError("Filter values must be a string, number or boolean.")


def _bind(value, ptype, params):
    name = f"p{len(params)}"
    params.append(StatementParameterListItem(name=name, value=_param_value(value), type=ptype))
    return f":{name}"


def _filter_clause(column, cond, ptype, params):
    if isinstance(cond, dict):
        if len(cond) != 1:
            raise MetricQueryError("Each filter takes exactly one operator.")
        ((op, arg),) = cond.items()
    else:
        op, arg = "eq", cond
    if op not in FILTER_OPS:
        raise MetricQueryError(f"Unknown filter operator {op!r}.")
    if op == "eq":
        return f"{column} = {_bind(arg, ptype, params)}"
    if op == "in":
        if not isinstance(arg, list) or not arg:
            raise MetricQueryError("'in' takes a non-empty list.")
        return f"{column} IN ({', '.join(_bind(v, ptype, params) for v in arg)})"
    if op == "between":
        if not isinstance(arg, list) or len(arg) != 2:
            raise MetricQueryError("'between' takes a two-item list.")
        low = _bind(arg[0], ptype, params)
        high = _bind(arg[1], ptype, params)
        return f"{column} BETWEEN {low} AND {high}"
    symbol = ">=" if op == "gte" else "<="
    return f"{column} {symbol} {_bind(arg, ptype, params)}"


def build_statement(view, *, measures, dimensions, filters, order_by, limit, max_rows):
    """Return (sql, parameters) for one allowlisted query. Values appear only in parameters."""
    measures = list(measures)
    dimensions = list(dimensions)
    if not measures:
        raise MetricQueryError("Choose at least one measure.")

    select = [f"{_ident(view.dimension(d))} AS {_ident(d)}" for d in dimensions]
    select += [f"MEASURE({_ident(view.measure(m))}) AS {_ident(m)}" for m in measures]

    params = []
    where = []
    for dim, cond in (filters or {}).items():
        column = _ident(view.dimension(dim))
        ptype = "DATE" if dim in view.date_dimensions else None
        where.append(_filter_clause(column, cond, ptype, params))

    order = []
    selected = set(measures) | set(dimensions)
    for name, direction in order_by or []:
        if name not in selected:
            raise MetricQueryError(f"Order by {name!r}: it must be a selected measure or dimension.")
        if direction not in ("asc", "desc"):
            raise MetricQueryError("Order direction must be 'asc' or 'desc'.")
        order.append(f"{_ident(name)} {direction.upper()}")

    if limit is None:
        limit = max_rows
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise MetricQueryError("limit must be a positive whole number.")

    sql = f"SELECT {', '.join(select)} FROM {view._quoted}"
    if where:
        sql += " WHERE " + " AND ".join(where)
    if dimensions:
        sql += " GROUP BY ALL"
    if order:
        sql += " ORDER BY " + ", ".join(order)
    sql += f" LIMIT {min(limit, max_rows)}"
    return sql, params


def _type_name(column):
    raw = getattr(column, "type_name", None)
    return str(getattr(raw, "value", raw) or "").upper()


def _convert(value, type_name):
    if value is None:
        return None
    if type_name in _INT_TYPES:
        return int(value)
    if type_name in _FLOAT_TYPES:
        return float(value)
    if type_name == "BOOLEAN":
        return str(value).lower() == "true"
    return value


class MetricViewClient:
    def __init__(self, *, kind, client, warehouse_id, timeout_seconds, max_rows):
        self._kind = kind
        self._client = client
        self._warehouse_id = warehouse_id
        self._timeout_seconds = timeout_seconds
        self._max_rows = max_rows

    def __repr__(self):
        return f"MetricViewClient(auth={self._kind!r}, warehouse_id={self._warehouse_id!r})"

    def query(self, view, *, measures=(), dimensions=(), filters=None, order_by=(), limit=None):
        """Run one allowlisted query on the warehouse. Rows are dicts keyed by api name."""
        sql, params = build_statement(
            view,
            measures=measures,
            dimensions=dimensions,
            filters=filters,
            order_by=order_by,
            limit=limit,
            max_rows=self._max_rows,
        )
        try:
            resp = self._client.statement_execution.execute_statement(
                warehouse_id=self._warehouse_id,
                statement=sql,
                parameters=params or None,
                wait_timeout=f"{self._timeout_seconds}s",
                on_wait_timeout=ExecuteStatementRequestOnWaitTimeout.CANCEL,
                row_limit=self._max_rows,
                disposition=Disposition.INLINE,
                format=Format.JSON_ARRAY,
            )
        except (PermissionDenied, Unauthenticated):
            raise AccessDenied(
                "Re-authorize to query these metrics. The app needs the SQL scope, and this user "
                "needs CAN USE on the warehouse and SELECT on the metric view."
            ) from None
        except Exception as exc:
            raise MetricQueryError(public_sdk_message(exc, subject="The query failed.", hint="Try again.")) from None

        state = resp.status.state
        if state in (StatementState.PENDING, StatementState.RUNNING):
            self._cancel(resp.statement_id)
            raise MetricQueryError("The query timed out. Try a narrower filter.")
        if state != StatementState.SUCCEEDED:
            error = getattr(resp.status, "error", None)
            message = getattr(error, "message", None) or ""
            raise MetricQueryError(
                public_sdk_message(RuntimeError(message), subject="The query failed.", hint="Try again.")
            )
        return self._shape(resp)

    def _cancel(self, statement_id):
        try:
            self._client.statement_execution.cancel_execution(statement_id)
        except Exception:
            pass  # Best effort. The warehouse still stops the statement at its own timeout.

    def _shape(self, resp):
        columns = [c.name for c in resp.manifest.schema.columns]
        types = [_type_name(c) for c in resp.manifest.schema.columns]
        raw = list(resp.result.data_array or [])
        total = resp.manifest.total_chunk_count or 1
        truncated = bool(resp.manifest.truncated)

        index = 1
        while len(raw) < self._max_rows and index < total:
            chunk = self._client.statement_execution.get_statement_result_chunk_n(resp.statement_id, index)
            raw.extend(chunk.data_array or [])
            index += 1
        if index < total:
            truncated = True
        if len(raw) > self._max_rows:
            raw = raw[: self._max_rows]
            truncated = True

        rows = [
            {name: _convert(value, types[i]) for i, (name, value) in enumerate(zip(columns, row))}
            for row in raw
        ]
        return QueryResult(columns=columns, rows=rows, truncated=truncated)


def warehouse_id_for(auth):
    """SQL warehouse for this identity; "" when none is configured.

    A signed-in user gets DATABRICKS_USER_WAREHOUSE_ID when it is set, else DATABRICKS_WAREHOUSE_ID.
    The app (service principal) always gets DATABRICKS_WAREHOUSE_ID.
    """
    kind, _ = parse_auth(auth)
    if kind == "user":
        user_warehouse = (os.environ.get(USER_WAREHOUSE_ENV) or "").strip()
        if user_warehouse:
            return user_warehouse
    return (os.environ.get(WAREHOUSE_ENV) or "").strip()


def metric_views(auth, *, warehouse_id=None, timeout_seconds=DEFAULT_TIMEOUT_SECONDS, max_rows=DEFAULT_MAX_ROWS):
    """Return a metric view client for `auth`.

    warehouse_id: defaults to DATABRICKS_WAREHOUSE_ID.
    timeout_seconds: the SQL statement wait, 5 to 50 seconds (the SDK's range).
    max_rows: hard cap on rows returned per query.
    """
    kind, token = parse_auth(auth)

    warehouse = (warehouse_id or os.environ.get(WAREHOUSE_ENV) or "").strip()
    if not warehouse:
        raise MetricConfigError(f"Set {WAREHOUSE_ENV} or pass warehouse_id=.")
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 5 <= timeout_seconds <= 50:
        raise MetricConfigError("timeout_seconds must be a whole number from 5 to 50.")
    if isinstance(max_rows, bool) or not isinstance(max_rows, int) or max_rows < 1:
        raise MetricConfigError("max_rows must be a positive whole number.")

    return MetricViewClient(
        kind=kind,
        client=client_for(kind, token),
        warehouse_id=warehouse,
        timeout_seconds=timeout_seconds,
        max_rows=max_rows,
    )
