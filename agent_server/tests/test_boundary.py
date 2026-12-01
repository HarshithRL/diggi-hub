"""agent_server never imports the backend (it reads data through the backend's HTTP page API)."""

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1]
# Top-level names of backend modules and web frameworks the backend uses.
FORBIDDEN = {"backend", "flask", "modules", "app", "hub", "profile", "chat", "auth", "metrics", "db", "gunicorn"}


def _imports(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            yield node.module.split(".")[0]


def test_agent_server_does_not_import_the_backend():
    files = [p for p in SRC.rglob("*.py") if "tests" not in p.parts]
    assert files
    offenders = [f"{p.relative_to(SRC)}: {name}" for p in files for name in _imports(p) if name in FORBIDDEN]
    assert offenders == []
