"""Start Lakeflow Jobs via the Databricks Jobs API.

`run_job(auth, job_id, job_parameters=None)` starts a run and returns a safe
payload. `get_run(auth, run_id)` reads a run's state. Both run as the signed-in
user (`{"user": token}`) or the app service principal (`{"app": "sp"}`).
No Flask imports.
"""

from __future__ import annotations

import os
from typing import Any

from databricks.sdk.errors import (
    InvalidParameterValue,
    NotFound,
    PermissionDenied,
    ResourceConflict,
    Unauthenticated,
)

from platform_databricks._errors import public_sdk_message
from platform_databricks.auth import parse_auth
from platform_databricks.client import client_for

HOST_ENV = "DATABRICKS_HOST"
_SUBJECT = "Could not start the job."
_HINT = "Check job permissions for the app service principal or CLI profile."


class JobError(Exception):
    """A Jobs API request failed. The message is safe to show."""

    status = 500


class JobConfigError(JobError):
    """Job id or parameters are missing / invalid."""

    status = 503


class JobPermissionError(JobError):
    """The caller may not start this job."""

    status = 403


class JobNotFound(JobError):
    """The job id does not exist."""

    status = 404


class JobConflict(JobError):
    """The job cannot start another run right now (e.g. concurrency)."""

    status = 409


def _translate(exc: BaseException, subject: str = _SUBJECT) -> JobError:
    msg = public_sdk_message(exc, subject=subject, hint=_HINT)
    if isinstance(exc, (PermissionDenied, Unauthenticated)):
        return JobPermissionError(msg)
    if isinstance(exc, NotFound):
        return JobNotFound(msg)
    if isinstance(exc, ResourceConflict):
        return JobConflict(msg)
    if isinstance(exc, InvalidParameterValue):
        return JobConfigError(msg)
    return JobError(msg)


def _parse_job_id(job_id: int | str) -> int:
    try:
        value = int(str(job_id).strip())
    except (TypeError, ValueError) as exc:
        raise JobConfigError("Job id is not configured.") from exc
    if value <= 0:
        raise JobConfigError("Job id is not configured.")
    return value


def _workspace_host(client) -> str:
    host = (os.environ.get(HOST_ENV) or "").strip().rstrip("/")
    if host:
        return host
    cfg = getattr(client, "config", None)
    raw = getattr(cfg, "host", None) if cfg is not None else None
    return (raw or "").strip().rstrip("/")


def run_url(host: str, job_id: int, run_id: int) -> str | None:
    """Databricks UI URL for a job run, or None when host is unknown."""
    if not host or not run_id:
        return None
    return f"{host}/jobs/{job_id}/runs/{run_id}"


def run_job(auth: dict, job_id: int | str, job_parameters: dict[str, Any] | None = None) -> dict:
    """Start a job run. Returns ``{job_id, run_id, run_url?}``."""
    kind, token = parse_auth(auth)
    jid = _parse_job_id(job_id)
    client = client_for(kind, token)
    params = {str(k): str(v) for k, v in (job_parameters or {}).items() if v is not None}
    try:
        if params:
            run = client.jobs.run_now(job_id=jid, job_parameters=params)
        else:
            run = client.jobs.run_now(job_id=jid)
    except Exception as exc:  # noqa: BLE001 - every SDK failure becomes a safe JobError
        raise _translate(exc) from None
    rid = int(getattr(run, "run_id", 0) or 0)
    if not rid:
        raise JobError("The job started but no run id was returned.")
    host = _workspace_host(client)
    out: dict[str, Any] = {"job_id": jid, "run_id": rid}
    url = run_url(host, jid, rid)
    if url:
        out["run_url"] = url
    return out

_PENDING_STATES = frozenset({"PENDING", "QUEUED", "BLOCKED", "WAITING_FOR_RETRY"})
_RUNNING_STATES = frozenset({"RUNNING", "TERMINATING"})
_DONE_RESULTS = frozenset({"SUCCESS", "SUCCESS_WITH_FAILURES"})
_CANCELLED_RESULTS = frozenset({"CANCELED", "EXCLUDED"})


def _name(value) -> str:
    """Enum member or plain string -> upper-case name ('' for None)."""
    return str(getattr(value, "value", value) or "").upper()


def run_state(life_cycle_state, result_state) -> str:
    """One of ``pending | running | done | failed | cancelled`` for a Jobs API run state."""
    life, result = _name(life_cycle_state), _name(result_state)
    if life in _PENDING_STATES:
        return "pending"
    if life in _RUNNING_STATES:
        return "running"
    if life == "SKIPPED" or result in _CANCELLED_RESULTS:
        return "cancelled"
    if result in _DONE_RESULTS:
        return "done"
    return "failed"


def get_run(auth: dict, run_id: int | str) -> dict:
    """State of one job run. Returns ``{job_id, run_id, state, run_url?}``."""
    kind, token = parse_auth(auth)
    try:
        rid = int(str(run_id).strip())
    except (TypeError, ValueError) as exc:
        raise JobConfigError("Run id is not valid.") from exc
    if rid <= 0:
        raise JobConfigError("Run id is not valid.")
    client = client_for(kind, token)
    try:
        run = client.jobs.get_run(run_id=rid)
    except Exception as exc:  # noqa: BLE001 - every SDK failure becomes a safe JobError
        raise _translate(exc, subject="Could not read the job run.") from None
    state = getattr(run, "state", None)
    jid = int(getattr(run, "job_id", 0) or 0)
    out: dict[str, Any] = {
        "job_id": jid,
        "run_id": rid,
        "state": run_state(getattr(state, "life_cycle_state", None), getattr(state, "result_state", None)),
    }
    url = getattr(run, "run_page_url", None) or run_url(_workspace_host(client), jid, rid)
    if url:
        out["run_url"] = url
    return out
