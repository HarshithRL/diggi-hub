"""backend/ and agent_server/ never import each other; texts agent_server copies from the backend stay in sync."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
ONTOLOGY = ROOT / "agent_server" / "packs" / "aladdin_v2" / "ontology.py"


def test_backend_does_not_import_agent_server():
    offenders = []
    for path in BACKEND.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else (
                [node.module] if isinstance(node, ast.ImportFrom) and node.module and node.level == 0 else [])
            offenders += [f"{path.relative_to(ROOT)}: {n}" for n in names if n.split(".")[0] == "agent_server"]
    assert offenders == []


def test_ontology_gap_text_matches_the_backend():
    from modules.aladdin_v2 import cockpit

    # Read as text: the backend must not import agent_server.
    tree = ast.parse(ONTOLOGY.read_text(encoding="utf-8"))
    copies = {t.id: ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
              for t in node.targets if isinstance(t, ast.Name) and t.id == "DOWNTIME_GAP"}
    assert copies["DOWNTIME_GAP"] == cockpit.DOWNTIME_GAP


def test_target_sheet_plants_match_the_ontology_codes():
    from modules.aladdin_v2 import savings

    tree = ast.parse(ONTOLOGY.read_text(encoding="utf-8"))
    plants = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == "PLANTS" for t in n.targets))
    assert savings.plant_targets("delfzijl")["sap_plant_code"] == plants["delfzijl"]["codes"]["product_costing_plant"]
    assert savings.plant_targets("kob") is None
