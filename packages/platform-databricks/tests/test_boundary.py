import ast
from pathlib import Path

FORBIDDEN = {"flask", "backend", "hub", "profile", "app", "auth", "shared"}
ROOT = Path(__file__).resolve().parents[1] / "src" / "platform_databricks"


def _top_level(module):
    return (module or "").split(".", 1)[0]


def test_package_imports_stay_inside_the_boundary():
    files = sorted(ROOT.rglob("*.py"))
    assert files, "expected platform_databricks sources"
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    continue
                names = [node.module or ""]
            else:
                continue
            for name in names:
                top = _top_level(name)
                assert top not in FORBIDDEN, f"{path.name} imports {name}"
