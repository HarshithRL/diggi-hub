"""gunicorn settings for the Databricks App (app.yaml). Local dev runs `python backend/app.py`.

Paths are absolute from this file. One worker: preferences and identity caches live in process memory.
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
    """Apply local CLI profile default from auth.yml when the env var is unset."""
    from config import apply_local_auth_defaults

    apply_local_auth_defaults()
