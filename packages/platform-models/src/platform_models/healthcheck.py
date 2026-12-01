"""Live capability check against the real AI Gateway.

    platform-models-healthcheck                 # all models
    platform-models-healthcheck -m fast -m gpt-5
    platform-models-healthcheck --json > report.json

For every chat model it probes: invoke, stream, tool calling and structured
output (with the model's configured method). For embeddings: dimensionality.
Run it in CI against each environment, and whenever the registry changes. It
is how the VERIFY items in models.yaml get confirmed.

Exit code is non-zero if any *required* check (invoke / embed) fails.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any

from pydantic import BaseModel, Field

from platform_models.factory import ModelFactory
from platform_models.registry import ModelKind, ModelSpec

PROMPT = "Reply with exactly one word: pong"


class _City(BaseModel):
    """A city and its country."""

    city: str = Field(description="City name")
    country: str = Field(description="Country name")


def _get_weather(location: str) -> str:
    """Get the current weather for a location."""
    return f"sunny in {location}"


@dataclass
class CheckResult:
    ok: bool
    ms: int
    detail: str = ""


@dataclass
class ModelReport:
    id: str
    service_name: str
    api: str
    checks: dict[str, CheckResult] = field(default_factory=dict)

    @property
    def required_ok(self) -> bool:
        required = ("invoke",) if "invoke" in self.checks else ("embed",)
        return all(self.checks[name].ok for name in required if name in self.checks)


def _timed(fn: Callable[[], str]) -> CheckResult:
    start = time.perf_counter()
    try:
        detail = fn()
        return CheckResult(True, int((time.perf_counter() - start) * 1000), detail)
    except Exception as exc:  # report, never crash the whole run
        message = f"{type(exc).__name__}: {exc}"
        return CheckResult(False, int((time.perf_counter() - start) * 1000), message[:300])


def _check_chat(factory: ModelFactory, spec: ModelSpec) -> dict[str, CheckResult]:
    model = factory.chat(spec.id, max_tokens=256)

    def invoke() -> str:
        msg = model.invoke(PROMPT)
        usage = msg.usage_metadata or {}
        return f"{msg.text.strip()[:40]!r} tokens={usage.get('total_tokens')}"

    def stream() -> str:
        chunks = list(model.stream(PROMPT))
        if not chunks:
            raise RuntimeError("no chunks received")
        return f"{len(chunks)} chunks"

    def tools() -> str:
        msg = model.bind_tools([_get_weather]).invoke("What's the weather in Paris? Use the tool.")
        if not msg.tool_calls:
            raise RuntimeError(f"no tool call returned; text={msg.text[:80]!r}")
        call = msg.tool_calls[0]
        return f"{call['name']}({json.dumps(call['args'])})"

    def structured() -> str:
        result = model.with_structured_output(_City).invoke("The Eiffel Tower's city and country.")
        if not isinstance(result, _City):
            raise RuntimeError(f"unexpected result type {type(result).__name__}")
        return f"{result.city}, {result.country} via {spec.capabilities.structured_output_method}"

    return {
        "invoke": _timed(invoke),
        "stream": _timed(stream),
        "tools": _timed(tools),
        "structured": _timed(structured),
    }


def _check_embeddings(factory: ModelFactory, spec: ModelSpec) -> dict[str, CheckResult]:
    emb = factory.embeddings(spec.id)

    def embed() -> str:
        vectors = emb.embed_documents(["What is Databricks?", "Unity AI Gateway"])
        return f"{len(vectors)} vectors × {len(vectors[0])} dims"

    return {"embed": _timed(embed)}


def run(factory: ModelFactory, selection: list[str] | None = None) -> list[ModelReport]:
    specs = (
        [factory.registry.resolve(s) for s in selection]
        if selection
        else list(factory.registry.models.values())
    )
    reports = []
    for spec in specs:
        report = ModelReport(spec.id, factory.registry.service_name(spec), spec.api.value)
        checker = _check_chat if spec.kind is ModelKind.CHAT else _check_embeddings
        report.checks = checker(factory, spec)
        reports.append(report)
    return reports


def _render_table(reports: list[ModelReport]) -> str:
    columns = ["invoke", "stream", "tools", "structured", "embed"]
    lines = [f"{'model':<30} {'api':<17} " + " ".join(f"{c:<11}" for c in columns)]
    lines.append("-" * len(lines[0]))
    for r in reports:
        cells = []
        for c in columns:
            check = r.checks.get(c)
            if check is None:
                cells.append(f"{'—':<11}")
            else:
                status = "PASS" if check.ok else "FAIL"
                cells.append(f"{status + f' {check.ms}ms':<11}")
        lines.append(f"{r.id:<30} {r.api:<17} " + " ".join(cells))
    failures = [(r.id, n, c.detail) for r in reports for n, c in r.checks.items() if not c.ok]
    if failures:
        lines.append("\nFailures:")
        lines.extend(f"  {model_id} / {name}: {detail}" for model_id, name, detail in failures)
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("-m", "--model", action="append", help="alias or id (repeatable)")
    parser.add_argument("--registry", help="path to models.yaml")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a table")
    args = parser.parse_args(argv)

    factory = ModelFactory.from_env(args.registry)
    reports = run(factory, args.model)

    if args.json:
        payload: list[dict[str, Any]] = [
            {**{k: v for k, v in asdict(r).items() if k != "checks"},
             "required_ok": r.required_ok,
             "checks": {n: asdict(c) for n, c in r.checks.items()}}
            for r in reports
        ]
        print(json.dumps(payload, indent=2))
    else:
        print(f"Gateway: {factory.base_url}\n")
        print(_render_table(reports))

    return 0 if all(r.required_ok for r in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
