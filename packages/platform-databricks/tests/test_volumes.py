"""Volume file tests with a fake Files API. No network."""

import io
from types import SimpleNamespace

import pytest
from databricks.sdk.errors import AlreadyExists, NotFound, PermissionDenied

import platform_databricks.volumes as vol
from platform_databricks import (
    AuthError,
    VolumeConflict,
    VolumeNotFound,
    VolumePathError,
    VolumePermissionError,
    volume_files,
)

SECRET = "eyJ-super-secret-token"
ROOT = "/Volumes/cat/sch/vol/Data"


def entry(path, is_dir=False, size=None, modified=None):
    name = path.rstrip("/").rsplit("/", 1)[-1]
    return SimpleNamespace(name=name, path=path, is_directory=is_dir, file_size=size, last_modified=modified)


class FakeFiles:
    def __init__(self):
        self.listing = []
        self.calls = []
        self.error = None
        self.seen = {}

    def _maybe_fail(self):
        if self.error:
            raise self.error

    def list_directory_contents(self, path):
        self.calls.append(("list", path))
        self._maybe_fail()
        return iter(self.listing)

    def download(self, path):
        self.calls.append(("download", path))
        self._maybe_fail()
        return SimpleNamespace(contents=io.BytesIO(b"hi"), content_type="text/csv", content_length=2)

    def upload(self, path, contents, overwrite=None):
        self.calls.append(("upload", path, contents.read(), overwrite))
        self._maybe_fail()


@pytest.fixture
def files(monkeypatch):
    fake = FakeFiles()
    seen = fake.seen

    def _client_for(kind, token):
        seen["kind"], seen["token"] = kind, token
        return SimpleNamespace(files=fake)

    monkeypatch.setattr(vol, "client_for", _client_for)
    return fake


def client():
    return volume_files({"user": SECRET}, ROOT + "/")


def test_runs_as_user_and_normalises_root(files):
    vf = client()
    assert vf.root == ROOT
    assert files.seen == {"kind": "user", "token": SECRET}
    assert SECRET not in repr(vf)


def test_app_auth_and_bad_auth(files):
    volume_files({"app": "sp"}, ROOT)
    assert files.seen["kind"] == "app"
    with pytest.raises(AuthError):
        volume_files({"user": ""}, ROOT)


@pytest.mark.parametrize("root", ["", "/tmp/x", "/Volumes/cat/sch", "/Volumes/cat/sch/vol/../x", None])
def test_root_must_be_a_volume_path(files, root):
    with pytest.raises(VolumePathError):
        volume_files({"app": "sp"}, root)


@pytest.mark.parametrize("rel", ["..", "a/../../b", "/etc", "a\\b", "a\x00b", "../Data2"])
def test_paths_cannot_leave_root(files, rel):
    with pytest.raises(VolumePathError):
        client().list(rel)
    assert files.calls == []


def test_list_returns_relative_paths_folders_first(files):
    files.listing = [
        entry(f"{ROOT}/b.csv", size=10, modified=1_700_000_000_000),
        entry(f"{ROOT}/zeta/", is_dir=True),
        entry(f"{ROOT}/A.txt", size=3),
        entry(f"{ROOT}/alpha/", is_dir=True),
    ]
    out = client().list("")
    assert files.calls == [("list", ROOT)]
    assert [e["path"] for e in out] == ["alpha", "zeta", "A.txt", "b.csv"]
    assert out[0]["size"] is None and out[0]["is_dir"] is True
    assert out[3]["size"] == 10 and out[3]["modified"].startswith("2023-11-14")


def test_list_subfolder(files):
    files.listing = [entry(f"{ROOT}/sub/x.json", size=1)]
    out = client().list("./sub/")
    assert files.calls == [("list", f"{ROOT}/sub")]
    assert out[0]["path"] == "sub/x.json"


def test_download(files):
    got = client().download("sub/report.csv")
    assert files.calls == [("download", f"{ROOT}/sub/report.csv")]
    assert (got.name, got.content_type, got.content_length, got.stream.read()) == (
        "report.csv", "text/csv", 2, b"hi")
    with pytest.raises(VolumePathError):
        client().download("")


def test_upload(files):
    out = client().upload("sub", "new.csv", io.BytesIO(b"abc"))
    assert files.calls == [("upload", f"{ROOT}/sub/new.csv", b"abc", False)]
    assert out["path"] == "sub/new.csv"
    client().upload("", "root.csv", io.BytesIO(b"x"), overwrite=True)
    assert files.calls[-1] == ("upload", f"{ROOT}/root.csv", b"x", True)


@pytest.mark.parametrize("name", ["", "..", "a/b", "a\\b", "."])
def test_upload_rejects_bad_names(files, name):
    with pytest.raises(VolumePathError):
        client().upload("", name, io.BytesIO(b""))


@pytest.mark.parametrize("error, kind", [
    (NotFound("missing " + SECRET), VolumeNotFound),
    (PermissionDenied("Bearer " + SECRET), VolumePermissionError),
    (AlreadyExists("exists"), VolumeConflict),
])
def test_errors_are_mapped_without_secrets(files, error, kind):
    files.error = error
    with pytest.raises(kind) as caught:
        client().list("")
    assert SECRET not in str(caught.value)
    assert caught.value.__cause__ is None
