"""Asset discovery tests with a fake WorkspaceClient. No network."""

from types import SimpleNamespace

import pytest
from databricks.sdk.errors import NotFound, PermissionDenied

import platform_databricks.assets as assets
from platform_databricks import (
    Asset,
    AssetConfigError,
    AssetNotFound,
    AssetPage,
    AssetPermissionError,
    apply_asset_filter,
    list_catalogs,
    list_genie_spaces,
    list_jobs,
    list_metric_views,
    list_pipelines_jobs,
    list_schemas,
    list_sql_warehouses,
    list_tables,
    list_workspace,
)


class FakeGenie:
    def __init__(self, spaces=None, error=None, next_token=None):
        self.spaces = spaces or []
        self.error = error
        self.next_token = next_token
        self.calls = []

    def list_spaces(self, page_size=None, page_token=None):
        self.calls.append({"page_size": page_size, "page_token": page_token})
        if self.error:
            raise self.error
        return SimpleNamespace(spaces=self.spaces, next_page_token=self.next_token)


class FakeWarehouses:
    def __init__(self, items=None, error=None):
        self.items = items or []
        self.error = error

    def list(self, page_size=None, page_token=None, run_as_user_id=None):
        if self.error:
            raise self.error
        return iter(self.items)


class FakeCatalogs:
    def __init__(self, items=None, error=None):
        self.items = items or []
        self.error = error
        self.calls = []

    def list(self, include_browse=None, include_unbound=None, max_results=None, page_token=None):
        self.calls.append({"max_results": max_results, "page_token": page_token})
        if self.error:
            raise self.error
        return iter(self.items)


class FakeSchemas:
    def __init__(self, items=None, error=None):
        self.items = items or []
        self.error = error
        self.calls = []

    def list(self, catalog_name, include_browse=None, max_results=None, page_token=None):
        self.calls.append({"catalog_name": catalog_name, "max_results": max_results})
        if self.error:
            raise self.error
        return iter(self.items)


class FakeTables:
    def __init__(self, items=None, error=None):
        self.items = items or []
        self.error = error
        self.calls = []

    def list(self, catalog_name, schema_name, **kwargs):
        self.calls.append({"catalog_name": catalog_name, "schema_name": schema_name})
        if self.error:
            raise self.error
        return iter(self.items)


class FakeJobs:
    def __init__(self, items=None, error=None):
        self.items = items or []
        self.error = error

    def list(self, expand_tasks=None, limit=None, name=None, offset=None, page_token=None):
        if self.error:
            raise self.error
        return iter(self.items)


class FakeWorkspace:
    def __init__(self, tree=None):
        # path -> list of ObjectInfo-like namespaces
        self.tree = tree or {}

    def list(self, path, notebooks_modified_after=None):
        return iter(self.tree.get(path, []))


class FakePipelines:
    def __init__(self, items=None):
        self.items = items or []

    def list_pipelines(self, filter=None, max_results=None, order_by=None, page_token=None):
        return iter(self.items)


class FakeCurrentUser:
    def __init__(self, email="me@example.com"):
        self.email = email

    def me(self):
        return SimpleNamespace(
            user_name=self.email,
            display_name="Me",
            emails=[SimpleNamespace(value=self.email, primary=True)],
        )


class FakeClient:
    def __init__(
        self,
        *,
        genie=None,
        warehouses=None,
        catalogs=None,
        schemas=None,
        tables=None,
        jobs=None,
        workspace=None,
        pipelines=None,
        email="me@example.com",
    ):
        self.genie = genie or FakeGenie()
        self.warehouses = warehouses or FakeWarehouses()
        self.catalogs = catalogs or FakeCatalogs()
        self.schemas = schemas or FakeSchemas()
        self.tables = tables or FakeTables()
        self.jobs = jobs or FakeJobs()
        self.workspace = workspace or FakeWorkspace()
        self.pipelines = pipelines or FakePipelines()
        self.current_user = FakeCurrentUser(email)
        self.config = SimpleNamespace(host="https://dbc.example.cloud.databricks.com")


@pytest.fixture
def patch_client(monkeypatch):
    def _install(client):
        monkeypatch.setattr(assets, "client_for", lambda kind, token: client)
        monkeypatch.delenv("DATABRICKS_HOST", raising=False)
        return client

    return _install


def test_list_genie_spaces_happy(patch_client):
    space = SimpleNamespace(space_id="sp-1", title="Sales", description="desc", owner="u@x.com")
    client = FakeClient(genie=FakeGenie(spaces=[space], next_token="tok2"))
    patch_client(client)
    page = list_genie_spaces({"app": "sp"}, page_size=10)
    assert len(page.items) == 1
    assert page.items[0].id == "sp-1"
    assert page.items[0].name == "Sales"
    assert page.items[0].type == "genie_space"
    assert page.next_page_token == "tok2"
    assert client.genie.calls[0]["page_size"] == 10


def test_list_genie_permission_denied(patch_client):
    client = FakeClient(genie=FakeGenie(error=PermissionDenied("nope")))
    patch_client(client)
    with pytest.raises(AssetPermissionError) as ei:
        list_genie_spaces({"app": "sp"})
    assert ei.value.status == 403


def test_list_sql_warehouses(patch_client):
    wh = SimpleNamespace(id="wh-1", name="prod", state="RUNNING", cluster_size="Medium", creator_name="a")
    patch_client(FakeClient(warehouses=FakeWarehouses(items=[wh])))
    page = list_sql_warehouses({"app": "sp"})
    assert page.items[0].id == "wh-1"
    assert page.items[0].metadata["status"] == "RUNNING"


def test_list_catalogs_and_schemas(patch_client):
    catalogs = FakeCatalogs(items=[SimpleNamespace(name="main", comment="c", owner="o")])
    schemas = FakeSchemas(items=[SimpleNamespace(name="sales", comment="", owner="o")])
    patch_client(FakeClient(catalogs=catalogs, schemas=schemas))
    cats = list_catalogs({"app": "sp"}, page_size=25)
    assert cats.items[0].metadata["catalog_name"] == "main"
    assert catalogs.calls[0]["max_results"] == 25
    sch = list_schemas({"app": "sp"}, catalog_name="main")
    assert sch.items[0].name == "sales"
    assert sch.items[0].metadata["catalog_name"] == "main"


def test_list_schemas_requires_catalog(patch_client):
    patch_client(FakeClient())
    with pytest.raises(AssetConfigError):
        list_schemas({"app": "sp"}, catalog_name="")


def test_list_tables_not_found(patch_client):
    tables = FakeTables(error=NotFound("missing"))
    patch_client(FakeClient(tables=tables))
    with pytest.raises(AssetNotFound) as ei:
        list_tables({"app": "sp"}, catalog_name="main", schema_name="sales")
    assert ei.value.status == 404


def test_list_tables_excludes_metric_views(patch_client):
    tables = FakeTables(
        items=[
            SimpleNamespace(
                name="orders",
                full_name="main.sales.orders",
                table_type="MANAGED",
                comment="",
                owner="o",
            ),
            SimpleNamespace(
                name="kpi",
                full_name="main.sales.kpi",
                table_type="METRIC_VIEW",
                comment="",
                owner="o",
            ),
            SimpleNamespace(
                name="v1",
                full_name="main.sales.v1",
                table_type="VIEW",
                comment="",
                owner="o",
            ),
        ]
    )
    patch_client(FakeClient(tables=tables))
    page = list_tables({"app": "sp"}, catalog_name="main", schema_name="sales")
    names = [i.name for i in page.items]
    assert names == ["orders", "v1"]
    assert all(i.type == "table" for i in page.items)


def test_list_metric_views_only(patch_client):
    tables = FakeTables(
        items=[
            SimpleNamespace(
                name="orders",
                full_name="main.sales.orders",
                table_type="MANAGED",
                comment="",
                owner="o",
            ),
            SimpleNamespace(
                name="kpi",
                full_name="main.sales.kpi",
                table_type="METRIC_VIEW",
                comment="metrics",
                owner="o",
            ),
        ]
    )
    patch_client(FakeClient(tables=tables))
    page = list_metric_views({"app": "sp"}, catalog_name="main", schema_name="sales")
    assert len(page.items) == 1
    assert page.items[0].name == "kpi"
    assert page.items[0].type == "metric_view"
    assert page.items[0].metadata["status"] == "METRIC_VIEW"


def test_list_jobs(patch_client):
    job = SimpleNamespace(
        job_id=42,
        settings=SimpleNamespace(name="nightly"),
        creator_user_name="ops",
    )
    patch_client(FakeClient(jobs=FakeJobs(items=[job])))
    page = list_jobs({"app": "sp"})
    assert page.items[0].id == "42"
    assert page.items[0].name == "nightly"


def test_list_workspace_one_level(patch_client):
    root = "/Users/me@example.com"
    tree = {
        root: [
            SimpleNamespace(path=f"{root}/shared", object_type="DIRECTORY"),
            SimpleNamespace(path=f"{root}/root_nb", object_type="NOTEBOOK"),
            SimpleNamespace(path=f"{root}/notes.txt", object_type="FILE"),
        ],
        f"{root}/shared": [
            SimpleNamespace(path=f"{root}/shared/child", object_type="NOTEBOOK"),
        ],
    }
    patch_client(FakeClient(workspace=FakeWorkspace(tree=tree), email="me@example.com"))
    page = list_workspace({"app": "sp"}, page_size=10)
    by_id = {i.id: i for i in page.items}
    assert f"{root}/shared" in by_id
    assert by_id[f"{root}/shared"].type == "folder"
    assert f"{root}/root_nb" in by_id
    assert by_id[f"{root}/root_nb"].type == "notebook"
    assert f"{root}/shared/child" not in by_id
    assert f"{root}/notes.txt" not in by_id


def test_list_workspace_folder_path(patch_client):
    root = "/Users/me@example.com"
    nested = f"{root}/shared"
    tree = {
        root: [SimpleNamespace(path=nested, object_type="DIRECTORY")],
        nested: [
            SimpleNamespace(path=f"{nested}/child", object_type="NOTEBOOK"),
            SimpleNamespace(path=f"{nested}/deep", object_type="DIRECTORY"),
        ],
    }
    patch_client(FakeClient(workspace=FakeWorkspace(tree=tree), email="me@example.com"))
    page = list_workspace({"app": "sp"}, folder_path=nested, page_size=10)
    types = {i.name: i.type for i in page.items}
    assert types == {"child": "notebook", "deep": "folder"}


def test_list_workspace_rejects_outside_home(patch_client):
    patch_client(FakeClient(email="me@example.com"))
    with pytest.raises(AssetConfigError, match="folder_path"):
        list_workspace({"app": "sp"}, folder_path="/Users/other@x.com")


def test_list_pipelines_jobs_merge(patch_client):
    pipes = FakePipelines(
        items=[SimpleNamespace(pipeline_id="p1", name="pipe", state="IDLE", creator_user_name="a")]
    )
    jobs = FakeJobs(
        items=[
            SimpleNamespace(
                job_id=7,
                settings=SimpleNamespace(name="job"),
                creator_user_name="b",
            )
        ]
    )
    patch_client(FakeClient(pipelines=pipes, jobs=jobs))
    page = list_pipelines_jobs({"app": "sp"}, page_size=10)
    types = {i.type for i in page.items}
    assert types == {"pipeline", "job"}


def test_apply_asset_filter_owner_or_can_run():
    page = AssetPage(
        items=[
            Asset(id="1", name="mine", type="job", metadata={"owner": "me@example.com"}),
            Asset(id="2", name="theirs", type="job", metadata={"owner": "other@x.com"}),
        ]
    )
    out = apply_asset_filter(page, "owner_or_can_run", "me@example.com")
    assert out.items[0].metadata["permission"] == "owner"
    assert out.items[1].metadata["permission"] == "can_run"
