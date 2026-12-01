from agent_server.graph.context import MAX_SNAPSHOT_BYTES, parse_snapshot
from agent_server.graph.prompt import render_page, system_prompt
from agent_server.packs.aladdin_v2 import ontology
from agent_server.packs.aladdin_v2.pack import ALADDIN_V2_PACK, step_label
from agent_server.packs.aladdin_v2.tools import TOOLS

PAGES = ALADDIN_V2_PACK.pages


def snap(**kw):
    base = {"module_id": "aladdin-v2", "page_id": "scrap", "path": "/aladdin-v2/scrap?plant=delfzijl", "plant": "delfzijl",
            "ui": {"sel": "TBS"}, "visible": {"waste_pct": 6.1}}
    base.update(kw)
    return base


def test_valid_snapshot_round_trips():
    s = parse_snapshot(snap(), module_id="aladdin-v2", pages=PAGES)
    assert s.page_id == "scrap" and s.ui == {"sel": "TBS"}


def test_bad_snapshots_are_ignored_not_raised():
    assert parse_snapshot(snap(module_id="governance"), module_id="aladdin-v2", pages=PAGES) is None
    assert parse_snapshot(snap(page_id="nowhere"), module_id="aladdin-v2", pages=PAGES) is None
    assert parse_snapshot(snap(extra="x"), module_id="aladdin-v2", pages=PAGES) is None
    assert parse_snapshot(snap(ui={"x": {"nested": 1}}), module_id="aladdin-v2", pages=PAGES) is None
    big = snap(visible={f"k{i}": "x" * 190 for i in range(20)})
    assert len(str(big)) > MAX_SNAPSHOT_BYTES
    assert parse_snapshot(big, module_id="aladdin-v2", pages=PAGES) is None
    assert parse_snapshot(None, module_id="aladdin-v2", pages=PAGES) is None
    assert parse_snapshot("not a dict", module_id="aladdin-v2", pages=PAGES) is None


def test_prompt_marks_visible_numbers_unverified_and_demo_pages():
    s = parse_snapshot(snap(ui={"demo": True}), module_id="aladdin-v2", pages=PAGES)
    text = render_page(s)
    assert "unverified" in text
    assert "demo" in text
    full = system_prompt(ALADDIN_V2_PACK, s)
    assert "A loss" in full and "Where the user is" in full and "Scrap (scrap)" in full


def test_ontology_covers_every_page_and_tool():
    assert set(PAGES) == set(ontology.PAGES)
    tool_names = {t.name for t in TOOLS}
    for page in ontology.PAGES.values():
        assert page["tool"] is None or page["tool"] in tool_names
        for m in page["metrics"]:
            assert m in ontology.METRICS, m
    assert ontology.DEFAULT_PLANT in ontology.PLANTS


def test_explain_finds_metrics_entities_and_sources():
    assert ontology.explain("conversion cost")["id"] == "conversion_cost"
    assert ontology.explain("B loss")["id"] == "b_loss"
    assert ontology.explain("derived")["kind"] == "source"
    assert ontology.explain("benchmark")["kind"] == "entity"
    assert ontology.explain("") is None


def test_step_labels_name_the_plant():
    assert step_label("get_cockpit", {}, "kob") == "Reading the cockpit for KOB (BE)"
    assert step_label("get_savings_opportunities", {"focus": "projects"}, None).startswith("Ranking improvement")
