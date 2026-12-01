"""List, download and upload files in a Unity Catalog volume.

`volume_files(auth, root)` returns a client that runs as the signed-in user ({"user": token}) or
as the app's service principal ({"app": "sp"}), so volume grants apply per user.

Every path a caller passes is relative to `root`, and every path this module returns is relative
too. A path that would leave `root` is rejected before any call is made.

No token or absolute path appears in an error message.
"""

import posixpath
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from databricks.sdk.errors import (
    AlreadyExists,
    NotFound,
    PermissionDenied,
    ResourceAlreadyExists,
    ResourceConflict,
    Unauthenticated,
)

from platform_databricks._errors import public_sdk_message
from platform_databricks.auth import parse_auth
from platform_databricks.client import client_for

_ROOT = re.compile(r"^/Volumes/[^/\s]+/[^/\s]+/[^/\s]+(/[^/]+)*/?$")
_SUBJECT = "Could not access the volume."
_HINT = "Check your access to this volume."


class VolumeError(Exception):
    """A volume request failed. The message is safe to show."""

    status = 500


class VolumePathError(VolumeError):
    """The path or file name is not allowed."""

    status = 400


class VolumePermissionError(VolumeError):
    """The caller may not read or write this path."""

    status = 403


class VolumeNotFound(VolumeError):
    """The path does not exist."""

    status = 404


class VolumeConflict(VolumeError):
    """The file already exists and overwrite was not requested."""

    status = 409


@dataclass(frozen=True)
class Download:
    stream: object
    content_type: str
    content_length: int | None
    name: str


def _check_root(root):
    if not isinstance(root, str) or not _ROOT.match(root.strip()) or ".." in root.split("/"):
        raise VolumePathError("The volume root must be /Volumes/<catalog>/<schema>/<volume>[/folder].")
    return root.strip().rstrip("/")


def _clean_rel(rel):
    """Normalised relative path ('' for the root). Rejects anything that could leave the root."""
    rel = "" if rel is None else str(rel)
    if "\\" in rel or "\x00" in rel or rel.startswith("/"):
        raise VolumePathError("Paths must be relative to the explorer root.")
    parts = [p for p in rel.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise VolumePathError("Paths must stay inside the explorer root.")
    return "/".join(parts)


def _check_name(name):
    name = (name or "").strip()
    if not name or name in (".", "..") or "/" in name or "\\" in name or "\x00" in name:
        raise VolumePathError("The file name is not allowed.")
    return name


def _iso(millis):
    if millis is None:
        return None
    try:
        return datetime.fromtimestamp(int(millis) / 1000, tz=timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _translate(exc):
    """Map an SDK error to a VolumeError with a safe message."""
    if isinstance(exc, (AlreadyExists, ResourceAlreadyExists, ResourceConflict)):
        return VolumeConflict("A file with that name already exists.")
    if isinstance(exc, NotFound):
        return VolumeNotFound("That file or folder was not found.")
    if isinstance(exc, (PermissionDenied, Unauthenticated)):
        return VolumePermissionError(public_sdk_message(exc, subject=_SUBJECT, hint=_HINT))
    return VolumeError(public_sdk_message(exc, subject=_SUBJECT, hint=_HINT))


class VolumeFiles:
    """File operations under one volume folder."""

    def __init__(self, client, root):
        self._client = client
        self.root = root

    def __repr__(self):
        return f"VolumeFiles(root={self.root!r})"

    def _abs(self, rel):
        path = posixpath.normpath(posixpath.join(self.root, rel)) if rel else self.root
        if path != self.root and not path.startswith(self.root + "/"):
            raise VolumePathError("Paths must stay inside the explorer root.")
        return path

    def _rel(self, abs_path):
        abs_path = (abs_path or "").rstrip("/")
        if abs_path == self.root:
            return ""
        if abs_path.startswith(self.root + "/"):
            return abs_path[len(self.root) + 1:]
        raise VolumePathError("The volume returned a path outside the explorer root.")

    def _entry(self, item, parent_rel):
        name = (item.name or posixpath.basename((item.path or "").rstrip("/"))).rstrip("/")
        rel = self._rel(item.path) if item.path else "/".join(p for p in (parent_rel, name) if p)
        return {
            "name": name,
            "path": rel,
            "is_dir": bool(item.is_directory),
            "size": None if item.is_directory else item.file_size,
            "modified": _iso(item.last_modified),
        }

    def list(self, rel=""):
        """Entries of a folder: folders first, then files, each by name."""
        rel = _clean_rel(rel)
        path = self._abs(rel)
        try:
            items = list(self._client.files.list_directory_contents(path))
        except Exception as exc:  # noqa: BLE001 - every SDK failure becomes a safe VolumeError
            raise _translate(exc) from None
        entries = [self._entry(item, rel) for item in items]
        entries.sort(key=lambda e: (not e["is_dir"], e["name"].lower()))
        return entries

    def download(self, rel):
        """A file's content stream with its type, length and name."""
        rel = _clean_rel(rel)
        if not rel:
            raise VolumePathError("Choose a file to download.")
        path = self._abs(rel)
        try:
            response = self._client.files.download(path)
        except Exception as exc:  # noqa: BLE001
            raise _translate(exc) from None
        return Download(
            stream=response.contents,
            content_type=response.content_type or "application/octet-stream",
            content_length=response.content_length,
            name=posixpath.basename(rel),
        )

    def upload(self, rel_dir, filename, fileobj, *, overwrite=False):
        """Write `fileobj` as `rel_dir/filename`. Raises VolumeConflict if it exists and overwrite is off."""
        rel_dir = _clean_rel(rel_dir)
        name = _check_name(filename)
        rel = "/".join(p for p in (rel_dir, name) if p)
        path = self._abs(rel)
        try:
            self._client.files.upload(path, fileobj, overwrite=bool(overwrite))
        except Exception as exc:  # noqa: BLE001
            raise _translate(exc) from None
        return {"name": name, "path": rel, "is_dir": False, "size": None, "modified": None}


def volume_files(auth, root):
    """A VolumeFiles client for `root`, running as the user or the app service principal."""
    kind, token = parse_auth(auth)
    root = _check_root(root)
    return VolumeFiles(client_for(kind, token), root)
