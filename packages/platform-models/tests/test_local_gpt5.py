from pathlib import Path

import pytest

import platform_models.factory as factory_module
from platform_models.auth import StaticTokenProvider
from platform_models.factory import ModelFactory
from platform_models.registry import Registry


REGISTRY = Path(__file__).parents[1] / "src/platform_models/models.yaml"
DIGGIBYTE_HOST = "https://adb-7488500312027058.18.azuredatabricks.net"


class FakeHttpClient:
    auth = None


def make_factory() -> ModelFactory:
    return ModelFactory(
        Registry.from_yaml(REGISTRY, environment="diggibyte"),
        StaticTokenProvider("test-token", DIGGIBYTE_HOST),
        http_client=FakeHttpClient(),
        http_async_client=FakeHttpClient(),
    )


def test_local_chat_aliases_follow_local_chat_alias_in_the_yaml(monkeypatch):
    captured = []

    def fake_build(spec, **kwargs):
        captured.append((spec, kwargs))
        return object()

    monkeypatch.setattr(factory_module, "build_chat_model", fake_build)
    monkeypatch.setattr(factory_module, "running_in_databricks_app", lambda: False)
    factory = make_factory()

    first = factory.chat("default")
    second = factory.chat("reasoning")

    assert factory.registry.local_chat_alias == "default"
    assert first is second
    assert [item[0].id for item in captured] == ["claude-haiku-4-5"]
    assert captured[0][1]["base_url"].endswith("/ai-gateway/mlflow/v1")
    assert captured[0][1]["service_name"] == "system.ai.claude-haiku-4-5"
    assert factory.fallback_middleware("default") is None


def test_without_local_chat_alias_local_requests_keep_their_alias(monkeypatch):
    captured = []
    monkeypatch.setattr(factory_module, "build_chat_model", lambda spec, **kw: captured.append(spec) or object())
    monkeypatch.setattr(factory_module, "running_in_databricks_app", lambda: False)
    factory = make_factory()
    factory.registry.local_chat_alias = None

    factory.chat("reasoning")

    assert captured[0].id == "gpt-5"


def test_default_alias_is_claude_haiku():
    assert make_factory().registry.aliases["default"] == "claude-haiku-4-5"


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
    assert captured["kwargs"]["base_url"].endswith("/ai-gateway/mlflow/v1")
    assert captured["kwargs"]["service_name"] == "system.ai.claude-haiku-4-5"


def test_service_names_are_system_ai():
    registry = Registry.from_yaml(REGISTRY, environment="diggibyte")
    assert registry.service_name(registry.resolve("default")) == "system.ai.claude-haiku-4-5"
    assert registry.service_name(registry.resolve("summary")) == "system.ai.claude-sonnet-4-6"
    assert registry.service_name(registry.resolve("embeddings")) == "system.ai.gte-large-en-v1-5"
