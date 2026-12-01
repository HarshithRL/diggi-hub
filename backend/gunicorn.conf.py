"""gunicorn settings for the Databricks App (app.yaml). Local dev still runs `python backend/app.py`.

Paths are absolute from this file, so they do not depend on the App's working directory.
One worker: preferences and the identity/client caches live in process memory. gthread keeps
SSE chat and file downloads from blocking each other.
"""

import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
ROOT = BACKEND.parent
_PATHS = [
    BACKEND,
    ROOT,
    ROOT / "packages" / "platform-databricks" / "src",
    ROOT / "packages" / "platform-database" / "src",
    ROOT / "packages" / "platform-models" / "src",
]
for _p in reversed(_PATHS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

chdir = str(BACKEND)
bind = f"0.0.0.0:{os.environ.get('DATABRICKS_APP_PORT', '8000')}"
workers = 1
worker_class = "gthread"
threads = 8
timeout = 120
graceful_timeout = 15
accesslog = None
errorlog = "-"


def on_starting(server):
    """Once, in the master, before workers fork: fail fast on bad DB settings, then set up Lakebase."""
    from db.store import check_db, resolve_backend

    check_db()
    if resolve_backend() == "lakebase":
        from db.bootstrap import bootstrap_lakebase
        from platform_databricks.client import clear_client_cache

        bootstrap_lakebase()
        # Workers fork from here: don't hand them the master's HTTP sessions.
        clear_client_cache()
