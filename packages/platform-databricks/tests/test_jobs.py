"""Jobs API tests with a fake WorkspaceClient. No network."""

from types import SimpleNamespace

import pytest
from databricks.sdk.errors import NotFound, PermissionDenied, ResourceConflict

import platform_databricks.jobs as jobs
from platform_databricks import (
    JobConflict,
    JobConfigError,
    JobNotFound,
    JobPermissionError,
    run_job,
)


class FakeJobsApi:
    def __init__(self):
        self.calls = []
        self.error = None
        self.run_id = 99

    def run_now(self, job_id, job_parameters=None):
        self.calls.append((job_id, job_parameters))
        if self.error:
            raise self.error
        return SimpleNamespace(run_id=self.run_id)


class FakeClient:
    def __init__(self, api):
        self.jobs = api
        self.config = SimpleNamespace(host="https://adb.example.net")


@pytest.fixture
def api(monkeypatch):
    fake = FakeJobsApi()
    monkeypatch.setattr(jobs, "client_for", lambda kind, token: FakeClient(fake))
    monkeypatch.delenv("DATABRICKS_HOST", raising=False)
    return fake


def test_run_job_happy(api):
    out = run_job({"app": "sp"}, "551515286996894", {"catalog": "automation_d"})
    assert out["job_id"] == 551515286996894
    assert out["run_id"] == 99
    assert out["run_url"] == "https://adb.example.net/jobs/551515286996894/runs/99"
    assert api.calls == [(551515286996894, {"catalog": "automation_d"})]


def test_run_job_missing_id():
    with pytest.raises(JobConfigError):
        run_job({"app": "sp"}, "")
    with pytest.raises(JobConfigError):
        run_job({"app": "sp"}, "0")


def test_run_job_permission_denied(api):
    api.error = PermissionDenied("nope")
    with pytest.raises(JobPermissionError) as ei:
        run_job({"app": "sp"}, 1)
    assert ei.value.status == 403


def test_run_job_not_found(api):
    api.error = NotFound("missing")
    with pytest.raises(JobNotFound) as ei:
        run_job({"app": "sp"}, 1)
    assert ei.value.status == 404


def test_run_job_conflict(api):
    api.error = ResourceConflict("busy")
    with pytest.raises(JobConflict) as ei:
        run_job({"app": "sp"}, 1)
    assert ei.value.status == 409


# ---- get_run ---------------------------------------------------------------------

from platform_databricks import get_run  # noqa: E402
from platform_databricks.jobs import run_state  # noqa: E402


class FakeRunsApi:
    def __init__(self, run=None, error=None):
        self.run, self.error, self.calls = run, error, []

    def get_run(self, run_id):
        self.calls.append(run_id)
        if self.error:
            raise self.error
        return self.run


def _fake_run(life, result=None, job_id=555, page_url=None):
    return SimpleNamespace(job_id=job_id, run_page_url=page_url,
                           state=SimpleNamespace(life_cycle_state=life, result_state=result))


@pytest.mark.parametrize("life, result, expected", [
    ("PENDING", None, "pending"),
    ("QUEUED", None, "pending"),
    ("BLOCKED", None, "pending"),
    ("RUNNING", None, "running"),
    ("TERMINATING", "SUCCESS", "running"),
    ("TERMINATED", "SUCCESS", "done"),
    ("TERMINATED", "FAILED", "failed"),
    ("TERMINATED", "TIMEDOUT", "failed"),
    ("TERMINATED", "CANCELED", "cancelled"),
    ("SKIPPED", None, "cancelled"),
    ("INTERNAL_ERROR", "FAILED", "failed"),
    (None, None, "failed"),
])
def test_run_state(life, result, expected):
    assert run_state(life, result) == expected


def test_run_state_accepts_sdk_enums():
    from databricks.sdk.service.jobs import RunLifeCycleState, RunResultState

    assert run_state(RunLifeCycleState.TERMINATED, RunResultState.SUCCESS) == "done"
    assert run_state(RunLifeCycleState.RUNNING, None) == "running"


def test_get_run_happy(monkeypatch):
    fake = FakeRunsApi(_fake_run("RUNNING"))
    monkeypatch.setattr(jobs, "client_for", lambda kind, token: FakeClient(fake))
    monkeypatch.delenv("DATABRICKS_HOST", raising=False)
    out = get_run({"app": "sp"}, "42")
    assert out == {"job_id": 555, "run_id": 42, "state": "running",
                   "run_url": "https://adb.example.net/jobs/555/runs/42"}
    assert fake.calls == [42]


def test_get_run_prefers_the_run_page_url(monkeypatch):
    fake = FakeRunsApi(_fake_run("TERMINATED", "SUCCESS", page_url="https://adb.example.net/#job/555/run/42"))
    monkeypatch.setattr(jobs, "client_for", lambda kind, token: FakeClient(fake))
    assert get_run({"app": "sp"}, 42)["run_url"] == "https://adb.example.net/#job/555/run/42"


@pytest.mark.parametrize("bad", ["", "abc", "0", "-3", "12; DROP"])
def test_get_run_rejects_a_bad_run_id(bad):
    with pytest.raises(JobConfigError):
        get_run({"app": "sp"}, bad)


def test_get_run_not_found_and_denied(monkeypatch):
    monkeypatch.setattr(jobs, "client_for", lambda kind, token: FakeClient(FakeRunsApi(error=NotFound("nope"))))
    with pytest.raises(JobNotFound):
        get_run({"app": "sp"}, 1)
    monkeypatch.setattr(jobs, "client_for",
                        lambda kind, token: FakeClient(FakeRunsApi(error=PermissionDenied("no"))))
    with pytest.raises(JobPermissionError):
        get_run({"app": "sp"}, 1)
