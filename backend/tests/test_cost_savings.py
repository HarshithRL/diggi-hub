"""Savings opportunities (A / B / C loss) for the cost module, and the scrap comments page."""

import pytest

from modules import get_dashboard_page
from modules.aladdin_v2 import savings


def _scrap(waste_m2=600_000.0, gross_m2=10_000_000.0, leaves=None):
    """A live scrap payload with the keys savings_payload reads."""
    leaves = leaves or [
        ("TBS", "TBS/01", "Boards to sort", 300_000.0, 120, 40),
        ("DRY", "DRY/02", "Dry edge damage", 200_000.0, 80, 10),
        ("WET", "WET/03", "Wet end break", 100_000.0, 30, 5),
    ]
    level1 = {}
    for l1, key, name, m2, n, nc in leaves:
        node = level1.setdefault(l1, {"code": l1, "name": l1, "family": l1, "m2": 0.0, "children": []})
        node["m2"] += m2
        node["children"].append({"code": key.split("/")[1], "key": key, "name": name, "m2": m2, "n": n,
                                 "n_comment": nc})
    return {
        "plant": {"id": "delfzijl", "name": "Delfzijl (NL)"},
        "period": "calendar 2025",
        "live": True,
        "source": {"kind": "databricks", "label": "live", "live_error": None},
        "kpis": [{"id": "waste_m2", "value": waste_m2, "source": "databricks"},
                 {"id": "waste_pct", "value": waste_m2 / gross_m2 * 100, "source": "derived"}],
        "level1": list(level1.values()),
        "rate": {"eur_per_m2": 0.9, "gross_m2": gross_m2, "source": "derived"},
        "gaps": [],
    }


def test_targets_are_normalised_fractions():
    doc = savings.targets()
    by_name = {p["plant_name"]: p for p in doc["plants"]}
    assert by_name["Delfzijl"]["bp_after"] == pytest.approx(0.96)
    assert by_name["Delfzijl"]["cost_m2_standard_board_eur"] == pytest.approx(1.33)
    assert by_name["Hartershofen"]["bp_after"] == pytest.approx(0.976)  # "97,6%" in the sheet
    assert by_name["Auneuil"]["bp_after"] == pytest.approx(0.968)  # "96,8%"
    assert all(p["bp_after"] is None or 0 < p["bp_after"] <= 1 for p in doc["plants"])


def test_benchmark_is_best_bp_after_target():
    bic = savings.benchmark(savings.targets())
    assert bic["plant"] == "Bundaberg"
    assert bic["scrap_pct"] == pytest.approx(0.015)


@pytest.mark.parametrize(
    "actual, a_pts, b_pts",
    [
        (0.06, 0.02, 0.025),  # above target: A to target, B from target to benchmark
        (0.03, 0.0, 0.015),  # between target and benchmark: B only
        (0.01, 0.0, 0.0),  # better than the benchmark: nothing to claim
    ],
)
def test_classify_splits_a_and_b(actual, a_pts, b_pts):
    got = savings.classify(actual, target_pct=0.04, bic_pct=0.015, gross_m2=1_000_000, eur_m2=2.0)
    assert got["a"]["gap_pts"] == pytest.approx(a_pts * 100)
    assert got["b"]["gap_pts"] == pytest.approx(b_pts * 100)
    assert got["a"]["m2"] == pytest.approx(a_pts * 1_000_000)
    assert got["b"]["eur"] == pytest.approx(b_pts * 1_000_000 * 2.0)


def test_delfzijl_savings_split_lineage_and_ranked_projects(monkeypatch):
    monkeypatch.setattr(savings, "scrap_payload", lambda plant, headers=None: _scrap())
    p = get_dashboard_page("aladdin-v2", "savings", params={"plant": "delfzijl"})

    assert p["available"] is True
    rows = {r["category"]: r for r in p["categories"]}
    assert set(rows) == {"A", "B", "C"}
    # 6% actual vs 4% target vs 1.5% benchmark, 10M gross m², €1.33/m² from the target sheet.
    assert rows["A"]["actual_pct"] == pytest.approx(6.0)
    assert rows["A"]["reference_pct"] == pytest.approx(4.0)
    assert rows["A"]["m2"] == pytest.approx(200_000)
    assert rows["A"]["eur"] == pytest.approx(200_000 * 1.33)
    assert rows["B"]["m2"] == pytest.approx(250_000)
    assert rows["B"]["reference"].startswith("Bundaberg")
    assert rows["C"]["eur"] is None
    assert p["eur_per_m2"]["value"] == pytest.approx(1.33)
    assert p["eur_per_m2"]["source"] == "targets"

    for r in p["categories"]:
        assert r["source"] in {"databricks", "derived", "targets", "gap"}

    projects = p["projects"]
    assert [x["rank"] for x in projects] == list(range(1, len(projects) + 1))
    assert projects == sorted(projects, key=lambda x: -x["saving_eur"])
    assert projects[0]["cause_key"] == "TBS/01"
    assert projects[0]["category"] == "A"
    # Projects split the A + B gap by each cause's share of waste, so they never exceed it.
    assert sum(x["saving_m2"] for x in projects) <= rows["A"]["m2"] + rows["B"]["m2"] + 1
    assert p["table"]["head"][0] == "Category"
    assert p["projects_table"]["head"][0] == "Rank"


def test_me_targets_are_reference_values_with_gap(monkeypatch):
    monkeypatch.setattr(savings, "scrap_payload", lambda plant, headers=None: _scrap())
    p = savings.savings_payload("delfzijl")
    ref = {r["id"]: r for r in p["references"]}
    assert ref["me_target"]["value"] == pytest.approx(90.0)
    assert ref["cost_1pct_me"]["value"] == pytest.approx(74_000)
    assert any(g["name"] == "Machine efficiency actuals" for g in p["gaps"])


def test_kob_has_no_targets_and_returns_a_gap():
    p = savings.savings_payload("kob")
    assert p["available"] is False
    assert p["categories"] == []
    assert p["gaps"]


def test_scrap_not_live_returns_unavailable(monkeypatch):
    dead = {**_scrap(), "live": False, "gaps": [{"name": "SFC waste", "status": "x", "detail": "down"}]}
    monkeypatch.setattr(savings, "scrap_payload", lambda plant, headers=None: dead)
    p = savings.savings_payload("delfzijl")
    assert p["available"] is False
    assert p["gaps"][0]["name"] == "SFC waste"


def test_scrap_comments_page_filters_in_python(monkeypatch):
    from modules.aladdin_v2 import scrap

    rows = [{"l1": "TBS", "l2": "01", "text": "edge crushed", "n": 4, "m2": 120.0},
            {"l1": "DRY", "l2": "02", "text": "dry", "n": 1, "m2": 10.0}]
    monkeypatch.setattr(scrap, "fetch_comments", lambda plant, auth, limit=400: rows)
    p = get_dashboard_page("aladdin-v2", "scrap_comments", params={"plant": "delfzijl", "level1": "TBS", "limit": "5"})
    assert p["available"] is True
    assert [c["text"] for c in p["comments"]] == ["edge crushed"]
    assert p["source"] == "databricks"


def test_scrap_comments_kob_is_unavailable():
    p = get_dashboard_page("aladdin-v2", "scrap_comments", params={"plant": "kob"})
    assert p["available"] is False
