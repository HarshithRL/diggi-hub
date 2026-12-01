import pytest

from platform_database import DatabaseConfigError, database


def _clear_pg_env(monkeypatch):
    for name in ("PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD", "PGSSLMODE"):
        monkeypatch.delenv(name, raising=False)


def test_local_reads_pg_environment(monkeypatch):
    _clear_pg_env(monkeypatch)
    monkeypatch.setenv("PGHOST", "db.local")
    monkeypatch.setenv("PGPORT", "6543")
    monkeypatch.setenv("PGDATABASE", "etex")
    monkeypatch.setenv("PGUSER", "dev")
    monkeypatch.setenv("PGPASSWORD", "s3cret")

    kwargs = database.local().connect_kwargs()

    assert kwargs == {
        "host": "db.local",
        "port": 6543,
        "dbname": "etex",
        "user": "dev",
        "password": "s3cret",
        "sslmode": "prefer",
    }


def test_sslmode_comes_from_pgsslmode_and_arguments_win(monkeypatch):
    _clear_pg_env(monkeypatch)
    monkeypatch.setenv("PGDATABASE", "etex")
    monkeypatch.setenv("PGUSER", "dev")
    monkeypatch.setenv("PGSSLMODE", "require")

    assert database.local().connect_kwargs()["sslmode"] == "require"
    assert database.local(sslmode="verify-full").connect_kwargs()["sslmode"] == "verify-full"


def test_arguments_win_over_environment(monkeypatch):
    _clear_pg_env(monkeypatch)
    monkeypatch.setenv("PGDATABASE", "from_env")
    monkeypatch.setenv("PGUSER", "env_user")

    kwargs = database.local(dbname="from_arg", user="arg_user", password="pw").connect_kwargs()

    assert kwargs["dbname"] == "from_arg"
    assert kwargs["user"] == "arg_user"
    assert kwargs["host"] == "localhost"
    assert kwargs["port"] == 5432


def test_missing_database_name_is_config_error(monkeypatch):
    _clear_pg_env(monkeypatch)
    monkeypatch.setenv("PGUSER", "dev")
    with pytest.raises(DatabaseConfigError, match="PGDATABASE"):
        database.local()


def test_missing_user_is_config_error(monkeypatch):
    _clear_pg_env(monkeypatch)
    monkeypatch.setenv("PGDATABASE", "etex")
    with pytest.raises(DatabaseConfigError, match="PGUSER"):
        database.local()


def test_bad_port_is_config_error(monkeypatch):
    _clear_pg_env(monkeypatch)
    with pytest.raises(DatabaseConfigError, match="PGPORT"):
        database.local(dbname="etex", user="dev", port="not-a-number")


def test_repr_never_shows_password(monkeypatch):
    _clear_pg_env(monkeypatch)
    provider = database.local(dbname="etex", user="dev", password="hunter2")
    assert "hunter2" not in repr(provider)
    assert "hunter2" not in repr(database.postgres(provider))


def test_postgres_requires_connect_kwargs():
    with pytest.raises(DatabaseConfigError, match="connect_kwargs"):
        database.postgres(object())


@pytest.mark.parametrize(
    "options",
    [
        {"min_size": -1},
        {"max_size": 0},
        {"min_size": 3, "max_size": 2},
        {"max_lifetime": 0},
        {"connect_timeout": -1},
    ],
)
def test_postgres_rejects_bad_pool_options(options):
    provider = database.local(dbname="etex", user="dev", password="")
    with pytest.raises(DatabaseConfigError):
        database.postgres(provider, **options)


def test_postgres_defaults_keep_lifetime_under_token_life():
    db = database.postgres(database.local(dbname="etex", user="dev", password=""))
    assert db._max_lifetime <= 3600
