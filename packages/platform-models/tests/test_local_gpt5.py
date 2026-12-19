from pathlib import Path

import pytest

import platform_models.factory as factory_module
from platform_models.auth import StaticTokenProvider
from platform_models.factory import ModelFactory
from platform_models.registry import Registry


REGISTRY = Path(__file__).parents[1] / "src/platform_models/models.yaml"
HAK_HOST = "https://diggibyte.databricks.com"
HAK_GATEWAY = "https://dbc-a1adf718-02a7.cloud.databricks.com"


class FakeHttpClient:
    auth = None


def make_factory() -> ModelFactory:
    return ModelFactory(
        Registry.from_yaml(REGISTRY, environment="hak"),
        StaticTokenProvider("test-token", HAK_HOST),
        http_client=FakeHttpClient(),
        http_async_client=FakeHttpClient(),
    )


def test_local_requests_honor_requested_alias_when_local_chat_alias_is_unset(monkeypatch):
    captured = []

    def fake_build(spec, **kwargs):
        captured.append((spec, kwargs))
        return object()

    monkeypatch.setattr(factory_module, "build_chat_model", fake_build)
    monkeypatch.setattr(factory_module, "running_in_databricks_app", lambda: False)
    factory = make_factory()

    first = factory.chat("default")
    second = factory.chat("reasoning")

    assert factory.registry.local_chat_alias is None
    assert "gpt-5" not in factory.registry.models
    assert first is not second
    assert [item[0].id for item in captured] == ["claude-haiku-5.5", "claude-opus-5.5"]
    assert captured[0][1]["base_url"] == HAK_GATEWAY + "/ai-gateway/mlflow/v1"
    assert captured[0][1]["service_name"] == "system.ai.claude-haiku-5-5"
    assert captured[1][1]["service_name"] == "system.ai.claude-opus-5-5"
    assert factory.fallback_middleware("default") is None


def test_explicit_local_chat_alias_routes_all_local_requests_to_configured_alias(monkeypatch):
    import yaml

    captured = []
    monkeypatch.setattr(factory_module, "build_chat_model", lambda spec, **kw: captured.append(spec) or object())
    monkeypatch.setattr(factory_module, "running_in_databricks_app", lambda: False)
    data = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))
    data["local_chat_alias"] = "default"
    data["environment"] = "hak"
    factory = ModelFactory(
        Registry.model_validate(data),
        StaticTokenProvider("test-token", HAK_HOST),
        http_client=FakeHttpClient(),
        http_async_client=FakeHttpClient(),
    )

    first = factory.chat("default")
    second = factory.chat("reasoning")

    assert first is second
    assert [spec.id for spec in captured] == ["claude-haiku-5.5"]


def test_default_alias_is_claude_haiku_5_5():
    assert make_factory().registry.aliases["default"] == "claude-haiku-5.5"


def test_unknown_local_chat_alias_is_rejected():
    import yaml

    data = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))
    data["local_chat_alias"] = "no-such-model"
    with pytest.raises(Exception, match="local_chat_alias"):
        Registry.model_validate(data)


def test_default_model_keeps_gateway_transport(monkeypatch):
    captured = {}

    def fake_build(spec, **kwargs):
        captured.update(spec=spec, kwargs=kwargs)
        return object()

    monkeypatch.setattr(factory_module, "build_chat_model", fake_build)
    monkeypatch.setattr(factory_module, "running_in_databricks_app", lambda: True)

    make_factory().chat("default")

    assert captured["spec"].local_only is False
    assert captured["kwargs"]["base_url"] == HAK_GATEWAY + "/ai-gateway/mlflow/v1"
    assert captured["kwargs"]["service_name"] == "system.ai.claude-haiku-5-5"


def test_service_names_are_system_ai():
    registry = Registry.from_yaml(REGISTRY, environment="hak")
    assert registry.service_name(registry.resolve("default")) == "system.ai.claude-haiku-5-5"
    assert registry.service_name(registry.resolve("summary")) == "system.ai.claude-sonnet-5-5"
    assert registry.service_name(registry.resolve("astra")) == "system.ai.gpt-6-3-astra"
    assert registry.service_name(registry.resolve("sol")) == "system.ai.gpt-6-2-sol"
    assert registry.service_name(registry.resolve("embeddings")) == "system.ai.gte-large-en-v1-5"


def test_hak_gateway_host_drives_base_url():
    factory = make_factory()
    assert factory.base_url == HAK_GATEWAY + "/ai-gateway/mlflow/v1"
    assert factory.registry.active_environment.host == HAK_HOST
    assert factory.registry.active_environment.gateway_host == HAK_GATEWAY
