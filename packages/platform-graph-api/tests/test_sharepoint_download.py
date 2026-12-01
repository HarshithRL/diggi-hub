"""Offline tests: change-detection fields in list_files, Retry-After parsing, streaming download."""

import importlib

import pytest

from platform_graph_api import FileDownloadError, SharePointNotFound

spmod = importlib.import_module("platform_graph_api.sharepoint")


class _Resp:
    def __init__(self, status=200, body=b"", headers=None, json_data=None):
        self.status_code = status
        self._body = body
        self.headers = headers or {}
        self._json = json_data
        self.ok = status < 400
        self.closed = False

    def json(self):
        return self._json

    def iter_content(self, chunk_size=1):
        for i in range(0, len(self._body), chunk_size):
            yield self._body[i:i + chunk_size]

    def close(self):
        self.closed = True


# ---- list_files --------------------------------------------------------

def test_list_files_requests_select_and_returns_change_fields(monkeypatch):
    seen = []

    def fake_get(url, headers=None, params=None, timeout=None, **kw):
        seen.append((url, params))
        return _Resp(json_data={"value": [{
            "id": "item-1", "name": "Agents Inventory.csv", "size": 99,
            "lastModifiedDateTime": "2026-11-15T09:07:38Z",
            "eTag": '"{etag}"', "cTag": '"c:ctag"',
            # lastModifiedBy omitted to match the P1.5 $select (no lastModifiedBy)
            "file": {"hashes": {"quickXorHash": "eng7vLY2gep53nQ960oblnZlekU="}},
        }]})

    monkeypatch.setattr(spmod.requests, "get", fake_get)
    files = spmod.list_files("drive-1", "Some Folder", "tok")

    assert seen[0][1] == {"$select": spmod.LIST_SELECT}
    assert "cTag" in spmod.LIST_SELECT and "eTag" in spmod.LIST_SELECT and "file" in spmod.LIST_SELECT
    # lastModifiedBy no longer in the P1.5 select (hash fields only); extraction falls back to None
    assert files == [{
        "id": "item-1", "name": "Agents Inventory.csv", "size": 99,
        "lastModified": "2026-11-15T09:07:38Z", "downloadUrl": None,
        "eTag": '"{etag}"', "cTag": '"c:ctag"',
        "quickXorHash": "eng7vLY2gep53nQ960oblnZlekU=",
        "lastModifiedBy": None,
    }]


def test_list_files_next_link_drops_params(monkeypatch):
    calls = []
    pages = [
        {"value": [], "@odata.nextLink": "https://graph.microsoft.com/v1.0/next?page=2"},
        {"value": []},
    ]

    def fake_get(url, headers=None, params=None, timeout=None, **kw):
        calls.append(params)
        return _Resp(json_data=pages.pop(0))

    monkeypatch.setattr(spmod.requests, "get", fake_get)
    spmod.list_files("drive-1", "Folder", "tok")
    assert calls[0] == {"$select": spmod.LIST_SELECT}
    assert calls[1] is None


def test_list_files_missing_hash_is_none(monkeypatch):
    def fake_get(url, headers=None, params=None, timeout=None, **kw):
        return _Resp(json_data={"value": [{"id": "x", "name": "a.csv", "file": {}}]})

    monkeypatch.setattr(spmod.requests, "get", fake_get)
    files = spmod.list_files("drive-1", "Folder", "tok")
    assert files[0]["quickXorHash"] is None


# ---- Retry-After -------------------------------------------------------

@pytest.mark.parametrize("value, expected", [
    (None, 1.0),
    ("5", 5.0),
    ("-3", 0.0),
    ("not a date", 1.0),
])
def test_retry_after_seconds_and_garbage(value, expected):
    assert spmod._retry_after_seconds(value) == expected


def test_retry_after_http_date_is_non_negative():
    # A date in the past must not produce a negative sleep.
    assert spmod._retry_after_seconds("Wed, 21 Oct 2015 07:28:00 GMT") == 0.0


# ---- download_file -----------------------------------------------------

def test_download_streams_to_dest(monkeypatch, tmp_path):
    payload = b"x" * 10_000 + b"end"
    monkeypatch.setattr(spmod.requests, "get",
                        lambda *a, **k: _Resp(body=payload))
    dest = tmp_path / "f.part"
    written = spmod.download_file("drive-1", "item-1", str(dest), "tok", chunk_size=4096)
    assert written == len(payload)
    assert dest.read_bytes() == payload


def test_download_retries_429_then_succeeds(monkeypatch, tmp_path):
    responses = [_Resp(status=429, headers={"Retry-After": "2"}), _Resp(body=b"ok")]
    sleeps = []
    monkeypatch.setattr(spmod.requests, "get", lambda *a, **k: responses.pop(0))
    monkeypatch.setattr(spmod.time, "sleep", lambda s: sleeps.append(s))
    dest = tmp_path / "f.part"
    assert spmod.download_file("d", "i", str(dest), "tok") == 2
    assert sleeps == [2.0]


def test_download_404_maps_to_not_found(monkeypatch, tmp_path):
    monkeypatch.setattr(spmod.requests, "get", lambda *a, **k: _Resp(status=404))
    with pytest.raises(SharePointNotFound):
        spmod.download_file("d", "i", str(tmp_path / "f.part"), "tok")


def test_download_500_maps_to_file_download_error(monkeypatch, tmp_path):
    monkeypatch.setattr(spmod.requests, "get", lambda *a, **k: _Resp(status=500))
    with pytest.raises(FileDownloadError):
        spmod.download_file("d", "i", str(tmp_path / "f.part"), "tok")


def test_download_network_error_is_retried_then_raised(monkeypatch, tmp_path):
    import requests

    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(spmod.requests, "get", boom)
    monkeypatch.setattr(spmod.time, "sleep", lambda s: None)
    with pytest.raises(FileDownloadError):
        spmod.download_file("d", "i", str(tmp_path / "f.part"), "tok")


def test_client_download_uses_bound_drive_and_token(monkeypatch, tmp_path):
    seen = {}

    def fake_download(drive_id, item_id, dest, token, chunk_size=0):
        seen.update(drive_id=drive_id, item_id=item_id, dest=dest, token=token)
        return 7

    class Provider:
        def acquire_token(self):
            return "tok"

    monkeypatch.setattr(spmod, "_load_task_paths", lambda: {
        "t": {"host": "h", "site_path": "/s", "folder_path": "f"}})
    monkeypatch.setattr(spmod, "resolve_site", lambda *a: "site-1")
    monkeypatch.setattr(spmod, "resolve_drive", lambda *a, **k: "drive-9")
    monkeypatch.setattr(spmod, "download_file", fake_download)

    client = spmod.sharepoint(Provider(), task="t")
    assert client.download("item-7", str(tmp_path / "x.part")) == 7
    assert seen == {"drive_id": "drive-9", "item_id": "item-7",
                    "dest": str(tmp_path / "x.part"), "token": "tok"}
