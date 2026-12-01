import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "platform_graph_api"
FORBIDDEN = {
    "flask", "fastapi", "starlette",
    "backend", "agent_server", "hub", "profile", "app", "auth", "shared",
    "platform_databricks", "platform_database", "platform_models",
}


def _top_level_imports(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            yield node.module.split(".")[0]


def test_package_imports_stay_inside_the_boundary():
    files = sorted(SRC.rglob("*.py"))
    assert files, "expected platform_graph_api sources"
    offenders = [
        f"{path.name}: {name}"
        for path in files
        for name in _top_level_imports(path)
        if name in FORBIDDEN
    ]
    assert offenders == []


def test_public_api_matches_all():
    import platform_graph_api

    for name in platform_graph_api.__all__:
        assert hasattr(platform_graph_api, name), name
