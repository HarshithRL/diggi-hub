-- agent_server tables. Applied at startup (idempotent). {schema} is AGENT_DB_SCHEMA (default etex_agent).
-- The LangGraph checkpoint tables are created in the same schema by AsyncPostgresSaver.setup().
create schema if not exists {schema};

create table if not exists {schema}.conversations (
    id          text primary key,              -- also the LangGraph thread_id ("cv_" + 32 hex)
    owner_email text not null,
    module_id   text not null,
    title       text not null,
    turns       integer not null default 0,
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now()
);

create index if not exists conversations_owner_idx
    on {schema}.conversations (owner_email, module_id, updated_at desc);
