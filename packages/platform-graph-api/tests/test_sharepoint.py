"""Offline tests for sharepoint: happy path, errors, secret safety."""

import importlib

import pytest

from platform_graph_api import (
    GraphAuthError,
    GraphPermissionError,
)
from platform_graph_api.auth import GraphTokenProvider

spmod = importlib.import_module("platform_graph_api.sharepoint")
sharepoint = spmod.sharepoint


class FakeProvider:
    def __init__(self, token="fake-token"):
        self._token = token

    def acquire_token(self):
        return self._token


def test_sharepoint_unknown_task():
    with pytest.raises(GraphAuthError):
        sharepoint(FakeProvider(), task="unknown-task")


def test_list_files_happy(monkeypatch):
    """Covers required $select (incl. file for hashes) and quickXorHash extraction.

    A file without quickXorHash (Graph omits hashes) returns None in the row;
    this makes classify return NO_HASH (not UNCHANGED).
    """
    captured = []

    def fake_get(url, token, params=None):
        if "/children" in url:
            captured.append(params)
            return {
                "value": [
                    {
                        "id": "f1",
                        "name": "file1.xlsx",
                        "size": 123,
                        "file": {"hashes": {"quickXorHash": "abc123"}},
                    },
                    {
                        "id": "f3",
                        "name": "nohash.xlsx",
                        "size": 99,
                        "file": {},
                    },
                    {"id": "f2", "name": "notes.txt", "size": 45, "file": {}},
                ]
            }
        if "/drives" in url:
            return {
                "value": [
                    {
                        "id": "drive-456",
                        "driveType": "documentLibrary",
                        "name": "Documents",
                    }
                ]
            }
        if "sites/" in url:
            return {"id": "site-123"}
        return {}

    monkeypatch.setattr(spmod, "_get", fake_get)

    client = sharepoint(FakeProvider(), task="gov-sharepoint-volume")
    files = client.list_files()
    assert len(files) == 2
    assert files[0]["name"] == "file1.xlsx"
    assert files[0]["quickXorHash"] == "abc123"
    assert files[1]["name"] == "nohash.xlsx"
    assert files[1]["quickXorHash"] is None  # triggers NO_HASH (not UNCHANGED) in classify
    assert captured, "children call must have happened"
    assert captured[0].get("$select") == "id,name,size,lastModifiedDateTime,eTag,cTag,file"


def test_print_all_files_gov_task(monkeypatch, capsys):
    def fake_get(url, *a, **k):
        if "/children" in url:
            return {"value": [{"id": "f1", "name": "data.xlsx", "size": 1024, "file": {}}]}
        if "/drives" in url:
            return {"value": [{"id": "drive-456", "driveType": "documentLibrary"}]}
        if "sites/" in url:
            return {"id": "site-123"}
        return {}

    monkeypatch.setattr(spmod, "_get", lambda url, token, params=None: fake_get(url))

    client = sharepoint(FakeProvider(), task="gov-sharepoint-volume")
    files = client.print_all_files()
    captured = capsys.readouterr()
    assert "Found 1 file(s) for task gov-sharepoint-volume" in captured.out
    assert "data.xlsx" in captured.out
    assert len(files) == 1


def test_permission_error(monkeypatch):
    def boom(url, token, params=None):
        raise GraphPermissionError("insufficient permissions")

    monkeypatch.setattr(spmod, "_get", boom)

    with pytest.raises(GraphPermissionError):
        sharepoint(FakeProvider(), task="gov-sharepoint-volume")


def test_list_versions_newest_first(monkeypatch):
    def fake_get(url, *a, **k):
        if "/versions" in url:
            return {
                "value": [
                    {
                        "id": "1.0",
                        "lastModifiedDateTime": "2026-11-14T08:01:00Z",
                        "size": 10,
                        "lastModifiedBy": {"application": {"displayName": "RPA"}},
                    },
                    {
                        "id": "2.0",
                        "lastModifiedDateTime": "2026-11-15T08:02:00Z",
                        "size": 20,
                        "lastModifiedBy": {"application": {"displayName": "RPA"}},
                    },
                ]
            }
        if "/children" in url:
            return {
                "value": [{"id": "f1", "name": "data.xlsx", "size": 20, "file": {}}]
            }
        if "/drives" in url:
            return {"value": [{"id": "drive-456", "driveType": "documentLibrary"}]}
        if "sites/" in url:
            return {"id": "site-123"}
        return {}

    monkeypatch.setattr(spmod, "_get", lambda url, token, params=None: fake_get(url))
    client = sharepoint(FakeProvider(), task="gov-sharepoint-volume")
    versions = client.list_versions("f1")
    assert [v["id"] for v in versions] == ["2.0", "1.0"]
    assert versions[0]["isCurrent"] is True
    rows = client.list_all_versions()
    assert len(rows) == 1
    assert rows[0]["name"] == "data.xlsx"
    assert len(rows[0]["versions"]) == 2


def test_secret_not_in_repr_or_error():
    bad = "super-secret-12345"
    provider = GraphTokenProvider(client_id="id", client_secret=bad, tenant_id="t")
    assert bad not in repr(provider)
    assert "secret" not in repr(provider).lower()
    try:
        raise GraphAuthError("token acquire failed: invalid_client")
    except GraphAuthError as exc:
        assert bad not in str(exc)
