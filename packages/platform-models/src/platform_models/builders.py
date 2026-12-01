"""Turn a validated ``ModelSpec`` into a LangChain model object.

Every model in the registry is reached through the Unity AI Gateway's
*unified* OpenAI-compatible API, so ``ChatOpenAI`` / ``OpenAIEmbeddings`` are
the right transport for all of them. The builder's job is to configure them
*correctly* for a non-OpenAI backend:

* ``use_responses_api`` is always set explicitly. ChatOpenAI otherwise infers
  the API partly from the model name, which is meaningless for UC names.
* ``temperature`` is dropped for models that reject it (GPT-5 reasoning family).
* ``with_structured_output()`` defaults to the spec's method instead of
  ChatOpenAI's ``json_schema``, which non-OpenAI models behind the gateway
  may not honour.
* Embeddings send raw strings, not tiktoken token IDs.
* The model profile is attached, since models.dev doesn't know UC names.
"""

from __future__ import annotations

import logging
from typing import Any, Literal

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from platform_models.registry import ModelSpec, WireApi

logger = logging.getLogger(__name__)

StructuredMethod = Literal["function_calling", "json_mode", "json_schema"]


class GatewayChatOpenAI(ChatOpenAI):
    """``ChatOpenAI`` with a per-model default for structured output.

    Identical to ``ChatOpenAI`` in every other respect, so it works anywhere a
    ``BaseChatModel`` is expected (create_agent, middleware, LangGraph).
    """

    default_structured_output_method: StructuredMethod = "function_calling"

    def with_structured_output(  # type: ignore[override]
        self,
        schema: Any = None,
        *,
        method: StructuredMethod | None = None,
        **kwargs: Any,
    ):
        return super().with_structured_output(
            schema, method=method or self.default_structured_output_method, **kwargs
        )


def _metadata(spec: ModelSpec, service_name: str) -> dict[str, str]:
    # Surfaces in LangSmith / MLflow traces, so every span says which
    # registry entry produced it, not just the opaque UC name.
    return {
        "model_factory.id": spec.id,
        "model_factory.family": spec.family,
        "model_factory.api": spec.api.value,
        "model_factory.service_name": service_name,
    }


def build_chat_model(
    spec: ModelSpec,
    *,
    service_name: str,
    base_url: str,
    api_key: str,
    params: dict[str, Any],
    default_headers: dict[str, str],
    http_client: Any | None = None,
    http_async_client: Any | None = None,
) -> GatewayChatOpenAI:
    params = dict(params)

    if not spec.capabilities.temperature and "temperature" in params:
        logger.warning(
            "dropping temperature=%s for %s: model does not support it",
            params.pop("temperature"),
            spec.id,
        )

    kwargs: dict[str, Any] = {
        "model": service_name,
        "base_url": base_url,
        "api_key": api_key,
        "use_responses_api": spec.api is WireApi.RESPONSES,
        "stream_usage": True,  # token usage on streamed calls, for cost tracking
        "default_headers": default_headers or None,
        "default_structured_output_method": spec.capabilities.structured_output_method,
        "metadata": _metadata(spec, service_name),
        "tags": [f"model:{spec.id}"],
        "http_client": http_client,
        "http_async_client": http_async_client,
    }
    if spec.profile:
        kwargs["profile"] = spec.profile
    if spec.api is WireApi.RESPONSES:
        # Standard content blocks (reasoning, text, tool calls) in .content.
        kwargs["output_version"] = "responses/v1"

    kwargs.update(params)
    return GatewayChatOpenAI(**kwargs)


def build_embeddings(
    spec: ModelSpec,
    *,
    service_name: str,
    base_url: str,
    api_key: str,
    params: dict[str, Any],
    default_headers: dict[str, str],
    http_client: Any | None = None,
    http_async_client: Any | None = None,
) -> OpenAIEmbeddings:
    kwargs: dict[str, Any] = {
        "model": service_name,
        "base_url": base_url,
        "api_key": api_key,
        "default_headers": default_headers or None,
        # OpenAIEmbeddings otherwise tokenizes with tiktoken and sends token IDs,
        # which non-OpenAI embedding models (GTE) cannot accept.
        "check_embedding_ctx_length": False,
        "tiktoken_enabled": False,
        "http_client": http_client,
        "http_async_client": http_async_client,
    }
    # Pass through only the params OpenAIEmbeddings understands; chat-only
    # params (temperature, max_tokens, ...) are irrelevant here.
    for key in ("timeout", "max_retries", "chunk_size", "dimensions"):
        if key in params:
            kwargs[key] = params[key]
    return OpenAIEmbeddings(**kwargs)
