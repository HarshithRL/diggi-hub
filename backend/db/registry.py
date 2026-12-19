"""YAML → database registry sync.

Upserts modules, models, and connectors by id. Never touches permission tables
(module_models, user_modules, user_module_models).
"""

from __future__ import annotations

from config import load_connectors_registry, load_models, load_modules


def sync_modules(conn) -> int:
    rows = load_modules().get("modules") or []
    for row in rows:
        conn.execute(
            """
            insert into modules (id, name, type, description, is_active)
            values (%(id)s, %(name)s, %(type)s, %(description)s, %(is_active)s)
            on conflict (id) do update set
                name = excluded.name,
                type = excluded.type,
                description = excluded.description,
                is_active = excluded.is_active,
                updated_at = now()
            """,
            {
                "id": str(row["id"]).strip(),
                "name": str(row["name"]).strip(),
                "type": str(row["type"]).strip(),
                "description": (str(row["description"]).strip() if row.get("description") else None),
                "is_active": bool(row.get("is_active", True)),
            },
        )
    return len(rows)


def sync_models(conn) -> int:
    rows = load_models().get("models") or []
    for row in rows:
        endpoint = row.get("endpoint_name")
        endpoint_name = None if endpoint in (None, "", "null") else str(endpoint).strip()
        release = row.get("release_date")
        release_date = None if release in (None, "", "null") else str(release).strip()
        conn.execute(
            """
            insert into models (
                id, name, model_type, publisher, endpoint_name, release_date, is_active
            )
            values (
                %(id)s, %(name)s, %(model_type)s, %(publisher)s,
                %(endpoint_name)s, %(release_date)s, %(is_active)s
            )
            on conflict (id) do update set
                name = excluded.name,
                model_type = excluded.model_type,
                publisher = excluded.publisher,
                endpoint_name = excluded.endpoint_name,
                release_date = excluded.release_date,
                is_active = excluded.is_active,
                updated_at = now()
            """,
            {
                "id": str(row["id"]).strip(),
                "name": str(row["name"]).strip(),
                "model_type": str(row["model_type"]).strip(),
                "publisher": str(row["publisher"]).strip(),
                "endpoint_name": endpoint_name,
                "release_date": release_date,
                "is_active": bool(row.get("is_active", True)),
            },
        )
    return len(rows)


def sync_connectors(conn) -> int:
    """Upsert connector registry from connectors.yml (no credentials)."""
    rows = load_connectors_registry().get("connectors") or []
    for row in rows:
        conn.execute(
            """
            insert into connectors (id, name, type, is_active)
            values (%(id)s, %(name)s, %(type)s, %(is_active)s)
            on conflict (id) do update set
                name = excluded.name,
                type = excluded.type,
                is_active = excluded.is_active,
                updated_at = now()
            """,
            {
                "id": str(row["id"]).strip(),
                "name": str(row["name"]).strip(),
                "type": str(row["type"]).strip(),
                "is_active": bool(row.get("is_active", True)),
            },
        )
    return len(rows)


def sync_registries(conn) -> dict:
    """Sync all YAML registries. Does not modify access grants."""
    return {
        "modules": sync_modules(conn),
        "models": sync_models(conn),
        "connectors": sync_connectors(conn),
    }
