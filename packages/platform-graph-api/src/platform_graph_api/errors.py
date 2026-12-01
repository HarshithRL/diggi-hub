"""Errors raised by platform_graph_api. Messages are safe to show: no tokens, secrets, hosts or URLs.

`status` is the HTTP status a route should answer with.
"""


class GraphError(Exception):
    """A Graph operation failed."""

    status = 500


class GraphAuthError(GraphError):
    """Auth failed or credentials missing/invalid."""

    status = 503


class GraphAPIError(GraphError):
    """Graph API call failed (non-auth)."""

    status = 500


class GraphPermissionError(GraphError):
    """Insufficient permissions for the SharePoint site/folder."""

    status = 403


class SharePointNotFound(GraphError):
    """Site, drive, folder or file not found."""

    status = 404


class FileDownloadError(GraphError):
    """Download or write of file content failed."""

    status = 500
