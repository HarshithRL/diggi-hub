"""Create the local schema and seed the power user and modules. Safe to run repeatedly.

Run from `backend/` with PYTHONPATH including packages/platform-database/src
(start-dev.ps1 sets this). Connection settings come from PGHOST, PGPORT,
PGDATABASE, PGUSER and PGPASSWORD.
"""

from pathlib import Path

from platform_database import database

SCHEMA_PATH = Path(__file__).with_name("schema.sql")

# Written on every run, so the name in the database always matches this file.
POWER_USER = {
    "email": "harshith.r@diggibyte.com",
    "name": "Harshith Raghunath",
}

MODULES = [
    {"slug": "aladdin", "name": "Aladdin", "icon": "shopping-cart", "sort_order": 1},
    {"slug": "aladdin-v2", "name": "Aladdin V2", "icon": "circle-dollar-sign", "sort_order": 2},
]


def apply_schema(conn):
    conn.execute(SCHEMA_PATH.read_text(encoding="utf-8"))


def rename_procurement_to_aladdin(conn):
    """Keep existing grants: update slug in place before seed upserts by slug."""
    conn.execute(
        """
        update modules
        set slug = 'aladdin', name = 'Aladdin'
        where slug = 'procurement'
        """
    )


def rename_cost_to_aladdin_v2(conn):
    """Keep existing grants: update slug in place before seed upserts by slug."""
    conn.execute(
        """
        update modules
        set slug = 'aladdin-v2', name = 'Aladdin V2'
        where slug = 'cost'
        """
    )


def deactivate_governance(conn):
    """Hide the retired Governance module without deleting historical grants."""
    conn.execute(
        """
        update modules
        set is_active = false, name = 'Governance (retired)'
        where slug = 'governance'
        """
    )


def seed(conn):
    rename_procurement_to_aladdin(conn)
    rename_cost_to_aladdin_v2(conn)
    deactivate_governance(conn)
    for module in MODULES:
        conn.execute(
            """
            insert into modules (slug, name, icon, sort_order, is_active)
            values (%(slug)s, %(name)s, %(icon)s, %(sort_order)s, true)
            on conflict (slug) do update set
                name = excluded.name,
                icon = excluded.icon,
                sort_order = excluded.sort_order
            """,
            module,
        )

    user_id = conn.execute(
        """
        insert into users (email, name, hub_access)
        values (%(email)s, %(name)s, true)
        on conflict (email) do update set
            name = excluded.name,
            hub_access = true
        returning id
        """,
        POWER_USER,
    ).fetchone()[0]

    # Power user gets admin on every module that exists now.
    conn.execute(
        """
        insert into user_modules (user_id, module_id, permission)
        select %(user_id)s, id, 'admin' from modules
        on conflict (user_id, module_id) do update set permission = 'admin'
        """,
        {"user_id": user_id},
    )


def main():
    db = database.postgres(database.local(), pooled=False)
    with db.connection() as conn:
        apply_schema(conn)
        seed(conn)
    print(f"Schema applied. Seeded {POWER_USER['email']} with admin on {len(MODULES)} modules.")


if __name__ == "__main__":
    main()
