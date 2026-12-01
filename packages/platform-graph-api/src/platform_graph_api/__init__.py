"""platform_graph_api: Microsoft Graph auth (M2M/U2M) and SharePoint ops for Etex apps.

No web framework imports. Caller passes auth provider (any with acquire_token() -> str).
"""

from .auth import GraphTokenProvider
from .errors import (
    FileDownloadError,
    GraphAPIError,
    GraphAuthError,
    GraphError,
    GraphPermissionError,
    SharePointNotFound,
)
from .sharepoint import sharepoint, sharepoint_client

__all__ = [
    "FileDownloadError",
    "GraphAPIError",
    "GraphAuthError",
    "GraphError",
    "GraphPermissionError",
    "GraphTokenProvider",
    "SharePointNotFound",
    "sharepoint",
    "sharepoint_client",
]
