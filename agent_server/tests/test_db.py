"""Postgres persistence against the local dev database, in a throwaway schema. Skipped without Postgres."""

import os
import uuid

import psycopg
import pytest
import pytest_asyncio
from langchain_core.messages import AIMessage
from platform_database import LocalProvider

from agent_server.db import AgentDatabase
from agent_server.graph.builder import build_agent
from agent_server.graph.context import AgentContext
from agent_server.graph.events import stream_turn
from agent_server.packs.aladdin_v2.pack import ALADDIN_V2_PACK

from .fakes import FakeBackend, ScriptedModel, tool_call

PG = {"host": os.environ.get("PGHOST", "127.0.0.1"), "port": int(os.environ.get("PGPORT", "5432")),
      "dbname": os.environ.get("PGDATABASE", "etex_hub"), "user": os.environ.get("PGUSER", "etex"),
      "password": os.environ.get("PGPASSWORD", "etex_local_dev")}


@pytest_asyncio.fixture
async def db():
    try:
        admin = psycopg.connect(**PG, connect_timeout=3, autocommit=True)
    except psycopg.OperationalError:
        pytest.skip("local Postgres is not reachable")
    schema = f"test_agent_{uuid.uuid4().hex[:10]}"
    database = await AgentDatabase.open(schema, provider=LocalProvider(**PG, sslmode="prefer"))
    try:
        yield database, schema, admin
    finally:
        await database.close()
        admin.execute(f'drop schema if exists "{schema}" cascade')
        admin.close()


@pytest.mark.asyncio
async def test_conversations_are_owner_scoped(db):
    database, *_ = db
    c = database.conversations
    await c.create("cv_" + "a" * 32, "alice@etex.com", "aladdin-v2", "First")
    await c.create("cv_" + "b" * 32, "bob@etex.com", "aladdin-v2", "Bob's")
    assert (await c.get("cv_" + "a" * 32, "bob@etex.com")) is None
    assert [r["title"] for r in await c.list_for("alice@etex.com", "aladdin-v2")] == ["First"]
    await c.touch("cv_" + "a" * 32, "alice@etex.com")
    assert (await c.get("cv_" + "a" * 32, "alice@etex.com"))["turns"] == 1
    assert await c.delete("cv_" + "a" * 32, "bob@etex.com") is False
    assert await c.delete("cv_" + "a" * 32, "alice@etex.com") is True


@pytest.mark.asyncio
async def test_setup_is_idempotent_and_tables_live_in_the_schema(db):
    database, schema, admin = db
    again = await AgentDatabase.open(schema, provider=LocalProvider(**PG, sslmode="prefer"))
    await again.close()
    tables = {r[0] for r in admin.execute(
        "select table_name from information_schema.tables where table_schema = %s", (schema,)).fetchall()}
    assert {"conversations", "checkpoints", "checkpoint_writes", "checkpoint_blobs"} <= tables


@pytest.mark.asyncio
async def test_history_persists_and_the_token_is_never_stored(db):
    database, schema, admin = db
    model = ScriptedModel(responses=[tool_call("get_savings_opportunities", {}, "t1"), AIMessage("A loss €266.0k.")])
    agent = build_agent(ALADDIN_V2_PACK, model=model, checkpointer=database.checkpointer)
    cid = "cv_" + uuid.uuid4().hex
    secret = "secret-user-token-123"
    ctx = AgentContext(email="alice@etex.com", module_id="aladdin-v2", conversation_id=cid, token=secret,
                       backend=FakeBackend())
    _ = [e async for e in stream_turn(agent, ALADDIN_V2_PACK, ctx, "A, B and C?", reply_id="a", model_name="m")]
    state = await agent.aget_state({"configurable": {"thread_id": cid}})
    assert [m.type for m in state.values["messages"]] == ["human", "ai", "tool", "ai"]

    dump = admin.execute(f'select string_agg(t::text, \'\') from (select * from "{schema}".checkpoints) t').fetchone()
    blobs = admin.execute(f'select string_agg(encode(blob, \'escape\'), \'\') from "{schema}".checkpoint_blobs'
                          ).fetchone()
    writes = admin.execute(f'select string_agg(encode(blob, \'escape\'), \'\') from "{schema}".checkpoint_writes'
                           ).fetchone()
    stored = "".join(x[0] or "" for x in (dump, blobs, writes))
    assert stored and secret not in stored

    await database.checkpointer.adelete_thread(cid)
    assert (await agent.aget_state({"configurable": {"thread_id": cid}})).values == {}
