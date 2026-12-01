import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "platform_database"
FORBIDDEN = {"flask", "backend", "platform_databricks", "databricks", "hub", "profile", "app", "auth"}


def _top_level_imports(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            yield node.module.split(".")[0]


def test_package_does_not_import_web_or_databricks_code():
    offenders = []
    for path in SRC.rglob("*.py"):
        for name in _top_level_imports(path):
            if name in FORBIDDEN:
                offenders.append(f"{path.name}: {name}")
    assert offenders == []
