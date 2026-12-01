"""Databricks App entry point (app.yaml `command`): the Flask backend and agent_server side by side.

  gunicorn   backend (Flask) on 0.0.0.0:$DATABRICKS_APP_PORT, the only port the App exposes
  uvicorn    agent_server on 127.0.0.1:8001, reached only by the backend over loopback

If either process exits, the other is stopped and this script exits non-zero, so the App restarts
both together instead of serving a half-working app. Local dev uses start-dev.ps1 instead.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRACE_S = 15


def main() -> int:
    env = os.environ.copy()
    env.setdefault("AGENT_SERVER_PORT", "8001")
    procs = {
        "agent_server": subprocess.Popen([sys.executable, "-m", "agent_server"], cwd=ROOT, env=env),
        "backend": subprocess.Popen([sys.executable, "-m", "gunicorn", "-c", "backend/gunicorn.conf.py", "app:app"],
                                    cwd=ROOT, env=env),
    }

    def stop(*_):
        for p in procs.values():
            if p.poll() is None:
                p.terminate()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    code = 0
    try:
        while True:
            for name, p in procs.items():
                rc = p.poll()
                if rc is not None:
                    print(f"serve_app: {name} exited with {rc}; stopping the app", file=sys.stderr, flush=True)
                    code = rc or 1
                    raise StopIteration
            time.sleep(1)
    except StopIteration:
        pass
    finally:
        stop()
        deadline = time.monotonic() + GRACE_S
        for p in procs.values():
            try:
                p.wait(timeout=max(0.1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                p.kill()
    return code


if __name__ == "__main__":
    sys.exit(main())
