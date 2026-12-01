"""Databricks SDK helpers shared by Etex apps.

No web framework imports. Routes stay in the backend.
"""

from platform_databricks.auth import (
    FORWARDED_ACCESS_TOKEN_HEADER,
    AccessDenied,
    AuthError,
    execution_mode,
    parse_auth,
    read_forwarded_token,
    require_app_host,
    require_local_profile,
)
from platform_databricks.client import client_for, workspace_client
from platform_databricks.lakebase_provider import LakebaseConfigError, lakebase
from platform_databricks.metric_query import (
    MetricConfigError,
    MetricQueryError,
    MetricView,
    MetricViewClient,
    QueryResult,
    metric_views,
)
from platform_databricks.user import fetch_identity, identity_fields, identity_from_user
from platform_databricks.jobs import (
    JobConflict,
    JobConfigError,
    JobError,
    JobNotFound,
    JobPermissionError,
    get_run,
    run_job,
)
from platform_databricks.volumes import (
    Download,
    VolumeConflict,
    VolumeError,
    VolumeFiles,
    VolumeNotFound,
    VolumePathError,
    VolumePermissionError,
    volume_files,
)

__all__ = [
    "FORWARDED_ACCESS_TOKEN_HEADER",
    "AuthError",
    "AccessDenied",
    "Download",
    "JobConflict",
    "JobConfigError",
    "JobError",
    "JobNotFound",
    "JobPermissionError",
    "LakebaseConfigError",
    "MetricConfigError",
    "MetricQueryError",
    "MetricView",
    "MetricViewClient",
    "QueryResult",
    "VolumeConflict",
    "VolumeError",
    "VolumeFiles",
    "VolumeNotFound",
    "VolumePathError",
    "VolumePermissionError",
    "client_for",
    "execution_mode",
    "fetch_identity",
    "identity_fields",
    "identity_from_user",
    "lakebase",
    "metric_views",
    "parse_auth",
    "read_forwarded_token",
    "require_app_host",
    "require_local_profile",
    "get_run",
    "run_job",
    "volume_files",
    "workspace_client",
]
