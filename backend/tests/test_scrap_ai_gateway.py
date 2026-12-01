"""Scrap AI asks the Unity AI Gateway alias, as the signed-in user."""

import pytest

from modules.aladdin_v2 import scrap_ai
from platform_databricks import AuthError


class _Message:
    def __init__(self, content, finish_reason=None):
        self.content = content
        self.response_metadata = {"finish_reason": finish_reason} if finish_reason else {}


class _Model:
    def __init__(self, result):
        self._result = result
        self.seen = None

    def invoke(self, prompt):
        from platform_models.auth import current_user_token

        self.seen = {"prompt": prompt, "token": current_user_token()}
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


class _Factory:
    def __init__(self, model):
        self.model = model
        self.alias = None
        self.overrides = None

    def chat(self, alias, **overrides):
        self.alias = alias
        self.overrides = overrides
        return self.model


def test_ask_uses_summary_alias_and_the_user_token(monkeypatch):
    model = _Model(_Message('{"themes": [], "projects": []}'))
    factory = _Factory(model)
    monkeypatch.setattr(scrap_ai, "_models", lambda: factory)

    text = scrap_ai._ask({"user": "user-token"}, "summarise scrap")

    assert text.startswith("{")
    assert factory.alias == "summary"
    assert factory.overrides == {"max_tokens": scrap_ai.MAX_TOKENS}
    assert model.seen["token"] == "user-token"
    assert model.seen["prompt"] == "summarise scrap"


def test_gateway_forbidden_asks_the_user_to_reauthorize(monkeypatch):
    class Denied(Exception):
        status_code = 403

    factory = _Factory(_Model(Denied("no")))
    monkeypatch.setattr(scrap_ai, "_models", lambda: factory)

    with pytest.raises(AuthError, match="ai-gateway") as caught:
        scrap_ai._ask({"user": "user-token"}, "summarise scrap")

    message = str(caught.value)
    assert "EXECUTE" in message
    assert "databricks-claude-sonnet-5-5" not in message
    assert "CAN QUERY" not in message


def test_summary_alias_is_the_gateway_sonnet():
    from platform_models.registry import Registry

    registry = Registry.from_yaml(environment="dev")
    spec = registry.resolve("summary")
    assert spec.id == "claude-sonnet-4-6"
    name = registry.service_name(spec)
    assert name == "automation_d.ai_models.gw_dev_claude-sonnet-4-6_aut"
    assert "databricks-claude-sonnet-5-5" not in name
