"""Config-driven module / model / connector registries."""

import pytest

from config import (
    load_connectors_registry,
    load_database,
    load_models,
    load_modules,
    reset_cache,
)
from authorization.permissions import can_use_model, effective_model_ids


@pytest.fixture(autouse=True)
def _clear_config_cache():
    reset_cache()
    yield
    reset_cache()


def test_load_database_config():
    cfg = load_database()
    assert cfg["default_backend"] in ("local", "postgres", "lakebase")
    assert cfg["schema"]
    assert cfg["identity_issuer"]


def test_load_modules_from_yaml():
    data = load_modules()
    assert data["schema_version"] == 1
    ids = [m["id"] for m in data["modules"]]
    assert ids == ["M01", "M02", "M03"]
    assert data["modules"][0]["name"] == "Aladdin"
    assert data["modules"][1]["is_active"] is False


def test_load_models_twenty_one():
    data = load_models()
    models = data["models"]
    assert len(models) == 21
    assert sum(1 for m in models if m["model_type"] == "llm") == 20
    assert sum(1 for m in models if m["model_type"] == "embedding") == 1
    ids = [m["id"] for m in models]
    assert "claude-sonnet-5.5" in ids
    assert "gte-large-en" in ids
    assert len(ids) == len(set(ids))


def test_load_connectors_registry():
    data = load_connectors_registry()
    ids = [c["id"] for c in data["connectors"]]
    assert ids == ["C01", "C02", "C03"]


def test_effective_models_intersection():
    assert effective_model_ids(
        ["claude-sonnet-5.5", "claude-opus-5.5", "gpt-oss-120b"],
        ["claude-sonnet-5.5", "gpt-oss-20b"],
    ) == {"claude-sonnet-5.5"}


def test_can_use_model_default_deny():
    assert can_use_model(
        user_active=True,
        module_active=True,
        model_active=True,
        has_module_access=True,
        module_allows_model=True,
        user_allows_model=True,
    )
    assert not can_use_model(
        user_active=True,
        module_active=True,
        model_active=True,
        has_module_access=True,
        module_allows_model=True,
        user_allows_model=False,
    )
    assert not can_use_model(
        user_active=False,
        module_active=True,
        model_active=True,
        has_module_access=True,
        module_allows_model=True,
        user_allows_model=True,
    )
