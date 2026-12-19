# platform-models

A model factory for LangChain agents running against **Databricks Unity AI Gateway**. Application code asks for a logical alias (`"default"`, `"summary"`, `"fast"`, `"embeddings"`). The factory resolves the alias through a validated registry, authenticates with Databricks SDK unified auth, and returns a standard LangChain `BaseChatModel` or `Embeddings` object that works with `create_agent`, middleware and LangGraph.

```python
from platform_models import ModelFactory

factory = ModelFactory.from_env()            # once, at startup
model   = factory.chat("default")            # claude-sonnet-4-6
fast    = factory.chat("fast", temperature=0)
emb     = factory.embeddings()               # gte-large-en-v1-5
```

## Install and run

```bash
pip install -e ".[dev]"
pytest -q                                    # 50 tests against a fake gateway, no network
platform-models-healthcheck                    # live capability matrix against your gateway
```

## Models

| Alias | Model id | Wire API |
|---|---|---|
| `default`, `fast`, `haiku` | `claude-haiku-4-5` | responses |
| | `claude-sonnet-4-6` | responses (first fallback for `default`) |
| `reasoning` | `gpt-5` | responses |
| `small` | `gpt-5-4-mini` | responses |
| | `gpt-5-6-luna` | responses |
| `open-weights` | `llama-4-maverick` | responses |
| | `meta-llama-3-3-70b-instruct` | chat_completions |
| `embeddings` | `gte-large-en-v1-5` | embeddings |
| `local-gpt5` | `GPT5` | chat_completions (local only) |

Outside Databricks Apps, every chat request is routed to `local_chat_alias` from `models.yaml` (now `default`, so Claude Haiku through the dev AI Gateway with your CLI profile); no fallback chain is used locally. Set `local_chat_alias: local-gpt5` to use the local GPT5 serving endpoint (`/serving-endpoints`, CLI profile) instead, or remove the key to keep each requested alias. A `local_only` model asked for by name is used as is, and is rejected inside a Databricks App.

Service names are rendered from the naming convention in `models.yaml`. For example, `claude-haiku-4-5` becomes `automation_d.ai_models.gw_dev_claude-haiku-4-5_aut`. Application code never contains them.

## Authentication: on behalf of the user

On Databricks Apps, every model call runs **as the signed-in user** by default (`auth.mode: user`). Databricks forwards the user's short-lived, downscoped token in the `x-forwarded-access-token` header. The factory sends that token to the AI Gateway, so the user's Unity Catalog permissions, the gateway's per-user rate limits and usage attribution all apply to the real person. No backend credential is shared.

```python
factory = ModelFactory.from_env()                 # once, at startup
app.add_middleware(ForwardedTokenMiddleware)      # FastAPI / any ASGI app
```

That is the whole integration. Models are still built once and cached. The token is never stored on them: it lives in a request-scoped context variable and is read per HTTP call. See `examples/databricks_app.py`, `examples/databricks.yml` and `examples/app.yaml`.

### Databricks setup (one-time, per environment)

1. **Add the `ai-gateway` user API scope** to the app (`user_api_scopes` in `databricks.yml`, or Authorization in the Apps UI). Your models live behind `/ai-gateway/...`, and this scope is separate from `model-serving`. Without it, the gateway returns 403. Add nothing else unless the app needs it.
2. **Grant users `EXECUTE` on the model services** in `automation_<d|a|p>.ai_models`, through groups rather than individuals. With user authorization, the user's own permissions decide access.
3. **Restart the app** after adding scopes. Users consent on first use.

### Guarantees (all covered by tests)

- **No shared identity under concurrency.** Concurrent async requests, threaded requests and `create_agent` tool loops each send their own user's token.
- **Fails closed.** A model call with no forwarded token inside Databricks Apps raises `MissingUserTokenError` *before* any request is sent. It never silently falls back to the app's service principal.
- **Local development works.** Outside Apps, with no header present, the factory uses your own `databricks auth login` identity (`local_dev_fallback`). This is disabled automatically inside Apps.
- **Tokens never appear** in reprs, errors or logs.

**Why the token is attached at the HTTP layer.** It isn't passed through `ChatOpenAI(api_key=callable)` because, for async calls, langchain-openai runs a sync key callable in `loop.run_in_executor`, which doesn't carry context variables into the worker thread. A per-request token would be invisible on the async path, which is what FastAPI and streaming use. `GatewayBearerAuth` runs inside the caller's own task, so it always sees the current request's identity.

### Background work runs as the app

Scheduled jobs, ingestion and anything without a user in the loop should use a separate factory with the app's service principal:

```python
background = ModelFactory.from_env(auth_mode="app")   # or MODEL_FACTORY_AUTH_MODE=app
```

Grant that service principal `EXECUTE` on only the model services it needs. Keeping two factories means the identities can never mix.

### Other frameworks

For non-ASGI servers, or when bridging from MLflow AgentServer, wrap the request handling yourself:

```python
with forwarded_user_token(request.headers.get("x-forwarded-access-token")):
    result = agent.invoke(...)
```

## Environments

One variable selects the environment, and the catalog follows it:

| `MODEL_FACTORY_ENVIRONMENT` | Catalog | Service name example |
|---|---|---|
| `dev` (YAML default on a laptop) | `automation_d` | `automation_d.ai_models.gw_dev_claude-haiku-4-5_aut` |
| `acc` | `automation_a` | `automation_a.ai_models.gw_acc_claude-haiku-4-5_aut` |
| `prod` | `automation_p` | `automation_p.ai_models.gw_prod_claude-haiku-4-5_aut` |

The catalog and the `gw_<env>` token are defined together per environment in `models.yaml`, so a deployment can't combine one environment's catalog with another's service names. The `acc` and `prod` tokens are marked VERIFY until confirmed.

**Safeguards:**

- **Unknown environment.** A value like `MODEL_FACTORY_ENVIRONMENT=production` fails at startup and lists the valid choices.
- **Missing environment on a Databricks App.** `DATABRICKS_HOST` is always set in Apps. If `MODEL_FACTORY_ENVIRONMENT` is also unset, startup fails instead of silently selecting `dev` (which would then reject the acceptance or prod workspace).
- **Wrong workspace.** Each environment has a `host`. The factory refuses to start when `DATABRICKS_HOST` points at a different workspace. This catches a prod deployment still carrying dev settings, and the reverse.
- **Shared catalogs.** Two environments can share a catalog only when each has a distinct workspace `host` (e.g. Diggi Dev vs Hak both using `system.ai.*`). Same catalog with the same or missing host is rejected.
- **Hard-coded names.** A model whose name doesn't follow the template can set `service_name`, but it must contain `{catalog}` (and may contain `{env}`), so it still moves with the environment.

`ModelFactory.from_env(environment="acc")` overrides the variable, which is useful in tests and one-off scripts. `MODEL_FACTORY_REGISTRY` still swaps the whole file if a model set genuinely differs per environment.

## Adding a model

1. Add an entry under `models:` with `kind`, `api`, `family`, `params`, `capabilities` and `profile`.
2. For a local-only serving endpoint, set `local_only: true`, `local_base_url`, and `local_model`; the factory rejects that model inside Databricks Apps.
3. Optionally point an alias or a fallback chain at it.
3. Run `platform-models-healthcheck -m <id>`. The registry is validated at load time, so a typo in an alias or fallback fails at startup, not mid-request.

Adding a provider outside the gateway (for example, Azure OpenAI direct) means adding one builder in `builders.py` and a new `api` value. No agent code changes.

## Runtime model selection and fallbacks

`ModelSelectionMiddleware` swaps the model per request based on an alias, read by default from `runtime.context.model_alias`. Pass `allowed={...}` whenever the alias can come from user input. `factory.fallback_middleware(alias)` builds LangChain's `ModelFallbackMiddleware` from the registry's fallback chain. The chains are deliberately cross-vendor, so one provider's outage doesn't take down the agent. See `examples/agent.py`.

## Design decisions

**Why `ChatOpenAI` rather than `init_chat_model` or `ChatDatabricks`.** Every model here is reached through the gateway's unified OpenAI-compatible API, so one transport class covers all of them. `init_chat_model` has no Databricks provider and would just dispatch to `ChatOpenAI` anyway. The factory's real value is in configuring that class correctly for a non-OpenAI backend:

- **`use_responses_api` is always set explicitly.** `ChatOpenAI` otherwise infers the API partly from the model name, which is meaningless for UC names.
- **`with_structured_output()` defaults to `function_calling`.** `ChatOpenAI`'s default is `json_schema`, which non-OpenAI models behind the gateway may not honour. The default is set per model with `capabilities.structured_output_method`.
- **`temperature` is dropped for models that reject it** (the GPT-5 reasoning family), with a warning.
- **Embeddings send raw strings.** Otherwise `OpenAIEmbeddings` sends tiktoken token IDs, which GTE can't accept.
- **Profiles are attached.** models.dev doesn't know UC service names, so `model.profile` would otherwise be `None` and summarization or structured-output middleware couldn't reason about the model. Profiles set `structured_output: false` so `create_agent` uses its tool-based strategy.

**Security.** Per-call overrides are restricted to an allow-list (`temperature`, `max_tokens`, `timeout`, `max_retries`, `reasoning`, `top_p`, `stop`). `base_url`, `api_key`, headers and the model name can never be overridden. This is the safe replacement for `configurable_fields="any"`. Token providers never print secrets in `repr`.

**Network.** `openai>=3` uses its own `httpx2` transport. Pass shared `httpx2.Client` / `httpx2.AsyncClient` objects to `ModelFactory(..., http_client=..., http_async_client=...)` to configure a corporate proxy, a custom CA bundle, or pool limits for every model at once.

**Observability.** Every model carries trace metadata (`model_factory.id`, `.family`, `.api`, `.service_name`) and a `model:<id>` tag, visible in LangSmith and MLflow traces. Streaming usage is enabled for token and cost accounting.

## Open items to confirm with the healthcheck

These depend on your workspace's gateway behaviour and couldn't be verified offline:

- **Tool calling and streaming** for every model through the unified Responses API, especially the Llama models.
- **`json_schema` structured output passthrough** for the GPT models. If it passes, set `structured_output_method: json_schema` and `profile.structured_output: true` for them.
- **Context windows** marked `VERIFY` for `gpt-5-4-mini`, `gpt-5-6-luna` and `llama-4-maverick`. The values are conservative placeholders.
- **Whether `temperature` is accepted** by `gpt-5-4-mini` and `gpt-5-6-luna`.
- **Multi-turn tool loops with reasoning models.** If they fail after a tool call, the gateway may not accept reasoning items replayed in history. `langchain-openai` documents this failure mode for non-OpenAI backends.
