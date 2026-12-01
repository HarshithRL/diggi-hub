"""Run agent_server: `python -m agent_server` (host and port from AGENT_SERVER_HOST / AGENT_SERVER_PORT).

On Windows psycopg's async driver needs a selector event loop, so the server is started on one.
"""

from __future__ import annotations

import asyncio
import os
import sys

import uvicorn


def main() -> None:
    config = uvicorn.Config(
        "agent_server.main:app",
        host=os.environ.get("AGENT_SERVER_HOST", "127.0.0.1"),
        port=int(os.environ.get("AGENT_SERVER_PORT", "8001")),
        log_level=os.environ.get("AGENT_LOG_LEVEL", "info"),
        access_log=False,
    )
    server = uvicorn.Server(config)
    if sys.platform == "win32":
        asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)
    else:
        server.run()


if __name__ == "__main__":
    main()
