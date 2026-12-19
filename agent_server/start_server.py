"""MLflow AgentServer entrypoint for diggi_hub + Aladdin.

Run (from repo root, with platform-models on PYTHONPATH)::

    python -m agent_server.start_server --port 8001
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any

# Repo root + package srcs before any local imports (script or -m).
_REPO_ROOT = Path(__file__).resolve().parent.parent
_PLATFORM_MODELS = _REPO_ROOT / "packages" / "platform-models" / "src"
_PLATFORM_DATABRICKS = _REPO_ROOT / "packages" / "platform-databricks" / "src"
_BACKEND = _REPO_ROOT / "backend"
for _p in (_REPO_ROOT, _PLATFORM_MODELS, _PLATFORM_DATABRICKS, _BACKEND):
    _s = str(_p)
    if _s not in sys.path:
        sys.path.insert(0, _s)

logger = logging.getLogger(__name__)


def _apply_auth_defaults() -> None:
    """Fill DATABRICKS_* / MODEL_FACTORY_* before ModelFactory builds.

    Matches ``start-dev.ps1`` / ``backend.config.apply_local_auth_defaults`` so a
    bare ``python -m agent_server.start_server`` cannot silently use a missing
    profile (e.g. the typo ``diggi_hak``).
    """
    profile = (os.environ.get("DATABRICKS_CONFIG_PROFILE") or "").strip()
    if profile == "diggi_hak":
        os.environ["DATABRICKS_CONFIG_PROFILE"] = "diggi-hak"
        logger.warning("rewrote DATABRICKS_CONFIG_PROFILE diggi_hak → diggi-hak")

    try:
        from config import apply_local_auth_defaults

        apply_local_auth_defaults()
    except Exception as exc:  # pragma: no cover - defensive laptop bootstrap
        logger.warning("apply_local_auth_defaults skipped: %s", exc)
        ws = (os.environ.get("DIGGI_WORKSPACE") or "hak").strip().lower()
        if ws == "dev":
            os.environ.setdefault("DATABRICKS_CONFIG_PROFILE", "diggi-dev")
            os.environ.setdefault(
                "DATABRICKS_HOST", "https://adb-7488500312027058.18.azuredatabricks.net"
            )
            os.environ.setdefault("MODEL_FACTORY_ENVIRONMENT", "dev")
        else:
            os.environ.setdefault("DATABRICKS_CONFIG_PROFILE", "diggi-hak")
            os.environ.setdefault("DATABRICKS_HOST", "https://diggibyte.databricks.com")
            os.environ.setdefault("MODEL_FACTORY_ENVIRONMENT", "hak")

    if not (os.environ.get("MODEL_FACTORY_ENVIRONMENT") or "").strip():
        ws = (os.environ.get("DIGGI_WORKSPACE") or "hak").strip().lower()
        os.environ["MODEL_FACTORY_ENVIRONMENT"] = "dev" if ws == "dev" else "hak"


_apply_auth_defaults()

import mlflow
from mlflow.genai.agent_server import AgentServer
from platform_models import ForwardedTokenMiddleware

# Registers @invoke once (cached module); must import before AgentServer serves.
import agent_server.core.invocations  # noqa: F401
from agent_server.core.config.loader import AGENT_SERVER_ROOT, load_aladdin_config
from agent_server.core.graph import get_diggi_hub


def _resolve_tracking_uri(tracking_uri: str) -> str:
    """Resolve relative file/sqlite URIs against ``agent_server/``."""
    if tracking_uri.startswith("sqlite:///"):
        rest = tracking_uri.removeprefix("sqlite:///")
        # Absolute Windows path: sqlite:///C:/...
        if rest.startswith("/") or (len(rest) >= 2 and rest[1] == ":"):
            return tracking_uri
        return f"sqlite:///{(AGENT_SERVER_ROOT / rest).resolve().as_posix()}"
    if "://" in tracking_uri:
        return tracking_uri
    path = Path(tracking_uri)
    if not path.is_absolute():
        path = (AGENT_SERVER_ROOT / path).resolve()
    return path.as_uri() if path.suffix else str(path)


def _init_mlflow(cfg: dict[str, Any]) -> None:
    """Configure tracking from YAML. Only ``backend: local`` is implemented."""
    mlflow_cfg = cfg.get("mlflow") or {}
    backend = (mlflow_cfg.get("backend") or "local").strip().lower()

    if backend == "databricks":
        raise NotImplementedError(
            "mlflow.backend=databricks is configured but not wired yet; "
            "set mlflow.backend=local in aladdin_agent.yml"
        )
    if backend != "local":
        raise ValueError(f"unknown mlflow.backend {backend!r}; expected 'local' or 'databricks'")

    local = mlflow_cfg.get("local") or {}
    tracking_uri = local.get("tracking_uri", "sqlite:///mlflow.db")
    experiment_name = local.get("experiment_name", "diggi-hub-aladdin")
    tracking_uri = _resolve_tracking_uri(tracking_uri)

    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(experiment_name)
    # Retail harness traces use a sibling experiment; create it eagerly.
    try:
        mlflow.set_experiment("diggi-hub-retail")
        mlflow.set_experiment(experiment_name)
    except Exception:  # noqa: BLE001
        logger.debug("could not pre-create diggi-hub-retail experiment", exc_info=True)
    # Autolog adds SQLite I/O on every model chunk; off by default for chat latency.
    # Set MLFLOW_LANGCHAIN_AUTOLOG=1 to enable full LangChain tracing.
    autolog = (os.environ.get("MLFLOW_LANGCHAIN_AUTOLOG") or "").strip().lower()
    if autolog in ("1", "true", "yes", "on"):
        mlflow.langchain.autolog()
        logger.info(
            "MLflow local tracing uri=%s experiment=%s autolog=on",
            tracking_uri,
            experiment_name,
        )
    else:
        logger.info(
            "MLflow local tracing uri=%s experiment=%s autolog=off "
            "(set MLFLOW_LANGCHAIN_AUTOLOG=1 to enable)",
            tracking_uri,
            experiment_name,
        )


def _build_app() -> tuple[Any, AgentServer, dict[str, Any]]:
    cfg = load_aladdin_config()
    _init_mlflow(cfg)
    # Eager-build graph so ModelFactory fails fast at startup.
    get_diggi_hub()
    from agent_server.core.agents.aladdin_agent import get_model_factory

    factory = get_model_factory()
    logger.info(
        "ModelFactory base_url=%s environment=%s profile=%s identity=%s",
        factory.base_url,
        factory.registry.environment,
        os.environ.get("DATABRICKS_CONFIG_PROFILE"),
        type(factory._token_provider).__name__,
    )
    server = AgentServer("ResponsesAgent")
    from agent_server.core.api import mount_aladdin_routes, mount_retail_routes

    mount_aladdin_routes(server.app)
    mount_retail_routes(server.app)
    return ForwardedTokenMiddleware(server.app), server, cfg


app, _agent_server, _cfg = _build_app()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    host = (_cfg.get("server") or {}).get("host", "127.0.0.1")
    # --port is parsed inside AgentServer.run; YAML default is applied via argv if absent.
    if "--port" not in sys.argv:
        port = (_cfg.get("server") or {}).get("port", 8001)
        sys.argv.extend(["--port", str(port)])
    _agent_server.run(app_import_string="agent_server.start_server:app", host=host)


if __name__ == "__main__":
    main()
