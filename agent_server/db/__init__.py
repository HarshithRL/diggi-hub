"""agent_server persistence: owner-scoped conversations and the LangGraph checkpointer, in one Postgres schema.

Same database settings as the backend (DB_BACKEND, LAKEBASE_ENDPOINT, PG*), its own schema
(AGENT_DB_SCHEMA, default ds_agent). Every conversation query filters on the owner's email.
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Protocol

from psycopg import sql
from psycopg.rows import dict_row

logger = logging.getLogger(__name__)

SCHEMA_FILE = Path(__file__).with_name("schema.sql")
BACKENDS = ("local", "postgres", "lakebase")


class ConversationStore(Protocol):
    async def create(self, conversation_id: str, email: str, module_id: str, title: str) -> dict: ...
    async def get(self, conversation_id: str, email: str) -> dict | None: ...
    async def list_for(self, email: str, module_id: str, limit: int = 50) -> list[dict]: ...
    async def touch(self, conversation_id: str, email: str) -> None: ...
    async def delete(self, conversation_id: str, email: str) -> bool: ...


def _row(r: dict) -> dict:
    out = dict(r)
    for k in ("created_at", "updated_at"):
        if isinstance(out.get(k), datetime):
            out[k] = out[k].isoformat()
    return out


class PostgresConversations:
    def __init__(self, pool, schema: str):
        self._pool = pool
        self._t = sql.Identifier(schema, "conversations")

    async def _one(self, query, args) -> dict | None:
        async with self._pool.connection() as conn:
            cur = await conn.execute(query, args)
            row = await cur.fetchone()
        return _row(row) if row else None

    async def create(self, conversation_id, email, module_id, title):
        q = sql.SQL("insert into {} (id, owner_email, module_id, title) values (%s, %s, %s, %s) returning *").format(
            self._t)
        return await self._one(q, (conversation_id, email, module_id, title))

    async def get(self, conversation_id, email):
        q = sql.SQL("select * from {} where id = %s and owner_email = %s").format(self._t)
        return await self._one(q, (conversation_id, email))

    async def list_for(self, email, module_id, limit=50):
        q = sql.SQL("select * from {} where owner_email = %s and module_id = %s "
                    "order by updated_at desc limit %s").format(self._t)
        async with self._pool.connection() as conn:
            cur = await conn.execute(q, (email, module_id, limit))
            rows = await cur.fetchall()
        return [_row(r) for r in rows]

    async def touch(self, conversation_id, email):
        q = sql.SQL("update {} set turns = turns + 1, updated_at = now() where id = %s and owner_email = %s").format(
            self._t)
        async with self._pool.connection() as conn:
            await conn.execute(q, (conversation_id, email))

    async def delete(self, conversation_id, email):
        q = sql.SQL("delete from {} where id = %s and owner_email = %s returning id").format(self._t)
        return await self._one(q, (conversation_id, email)) is not None


def resolve_provider():
    """Connection provider for the configured backend, like backend/db/store.py (fails closed on an App)."""
    from platform_database import DatabaseConfigError, database
    from platform_databricks import execution_mode, lakebase

    on_app = execution_mode(None) == "databricks_app"
    backend = (os.environ.get("DB_BACKEND") or ("" if on_app else "local")).strip().lower()
    if backend not in BACKENDS:
        raise DatabaseConfigError(f"DB_BACKEND must be one of: {', '.join(BACKENDS)}.")
    if backend == "local" and on_app:
        raise DatabaseConfigError("DB_BACKEND=local is not allowed on a Databricks App.")
    if backend == "lakebase":
        return lakebase({"app": "sp"})
    return database.local()


def connection_kwargs(provider, schema: str):
    """Async kwargs callable for the pool: fresh credentials per connection (Lakebase tokens rotate)."""

    async def kwargs() -> dict:
        base = await asyncio.to_thread(provider.connect_kwargs)
        return {**base, "options": f"-c search_path={schema}", "autocommit": True, "prepare_threshold": 0,
                "row_factory": dict_row}

    return kwargs


class AgentDatabase:
    """The pool, the conversations store and the LangGraph checkpointer."""

    def __init__(self, pool, conversations: PostgresConversations, checkpointer):
        self.pool, self.conversations, self.checkpointer = pool, conversations, checkpointer

    @classmethod
    async def open(cls, schema: str, provider=None) -> "AgentDatabase":
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
        from psycopg_pool import AsyncConnectionPool

        pool = AsyncConnectionPool(kwargs=connection_kwargs(provider or resolve_provider(), schema), min_size=1,
                                   max_size=6, max_lifetime=1800, timeout=15, open=False,
                                   check=AsyncConnectionPool.check_connection, name="agent_server")
        await pool.open(wait=True, timeout=30)
        ddl = SCHEMA_FILE.read_text(encoding="utf-8").replace("{schema}", schema)
        async with pool.connection() as conn:
            for statement in (s.strip() for s in ddl.split(";")):
                body = "\n".join(line for line in statement.splitlines() if not line.strip().startswith("--"))
                if body.strip():
                    await conn.execute(body)
        saver = AsyncPostgresSaver(pool)
        await saver.setup()
        logger.info("agent_server database ready (schema %s)", schema)
        return cls(pool, PostgresConversations(pool, schema), saver)

    async def close(self) -> None:
        await self.pool.close()
