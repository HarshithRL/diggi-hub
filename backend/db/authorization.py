"""Default-deny authorization for module and model access.

Effective models for a user in a module:
  M_effective = M_module ∩ M_user,module
"""

from __future__ import annotations

from psycopg.rows import dict_row

from db.connection import get_db


def user_has_module(user_id, module_id: str) -> bool:
    with get_db().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                select 1
                from user_modules um
                join users u on u.id = um.user_id
                join modules m on m.id = um.module_id
                where um.user_id = %(user_id)s
                  and um.module_id = %(module_id)s
                  and u.is_active
                  and m.is_active
                """,
                {"user_id": user_id, "module_id": module_id},
            )
            return cur.fetchone() is not None


def user_can_use_model(user_id, module_id: str, model_id: str) -> bool:
    """True only when user, module, model, and both allowlists are active/granted."""
    with get_db().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                select 1
                from effective_user_models
                where user_id = %(user_id)s
                  and module_id = %(module_id)s
                  and model_id = %(model_id)s
                """,
                {"user_id": user_id, "module_id": module_id, "model_id": model_id},
            )
            return cur.fetchone() is not None


def list_effective_models(user_id, module_id: str | None = None) -> list[dict]:
    sql = """
        select user_id, module_id, model_id, model_name, model_type, endpoint_name
        from effective_user_models
        where user_id = %(user_id)s
    """
    params: dict = {"user_id": user_id}
    if module_id:
        sql += " and module_id = %(module_id)s"
        params["module_id"] = module_id
    sql += " order by module_id, model_id"
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            return list(cur.fetchall())


def list_user_modules(user_id) -> list[dict]:
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                select m.id, m.name, m.type, m.description, m.is_active
                from user_modules um
                join modules m on m.id = um.module_id
                join users u on u.id = um.user_id
                where um.user_id = %(user_id)s
                  and u.is_active
                  and m.is_active
                order by m.id
                """,
                {"user_id": user_id},
            )
            return list(cur.fetchall())
