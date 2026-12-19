"""Databricks App entry point (app.yaml `command`): the Flask backend and agent_server side by side.

  gunicorn   backend (Flask) on 0.0.0.0:$DATABRICKS_APP_PORT, the only port the App exposes
  uvicorn    agent_server on 127.0.0.1:8001, reached only by the backend over loopback

The App stays up as long as the backend is alive. If agent_server exits, we log and retry
while keeping the UI up. Local demos use start-dev.ps1.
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
AGENT_RESTART_S = 5


def main() -> int:
    env = os.environ.copy()
    env.setdefault("AGENT_SERVER_PORT", "8001")
    agent_cmd = [
        sys.executable,
        "-m",
        "agent_server.start_server",
        "--port",
        env["AGENT_SERVER_PORT"],
    ]
    backend_cmd = [
        sys.executable,
        "-m",
        "gunicorn",
        "-c",
        "backend/gunicorn.conf.py",
        "app:app",
    ]

    backend = subprocess.Popen(backend_cmd, cwd=ROOT, env=env)
    agent = subprocess.Popen(agent_cmd, cwd=ROOT, env=env)

    def stop(*_):
        for p in (agent, backend):
            if p is not None and p.poll() is None:
                p.terminate()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    code = 0
    try:
        while True:
            brc = backend.poll()
            if brc is not None:
                print(
                    f"serve_app: backend exited with {brc}; stopping the app",
                    file=sys.stderr,
                    flush=True,
                )
                code = brc or 1
                break

            arc = agent.poll()
            if arc is not None:
                print(
                    f"serve_app: agent_server exited with {arc}; "
                    f"restarting in {AGENT_RESTART_S}s (backend stays up)",
                    file=sys.stderr,
                    flush=True,
                )
                time.sleep(AGENT_RESTART_S)
                if backend.poll() is not None:
                    continue
                agent = subprocess.Popen(agent_cmd, cwd=ROOT, env=env)
            else:
                time.sleep(1)
    finally:
        stop()
        deadline = time.monotonic() + GRACE_S
        for p in (agent, backend):
            if p is None:
                continue
            try:
                p.wait(timeout=max(0.1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                p.kill()
    return code


if __name__ == "__main__":
    sys.exit(main())
