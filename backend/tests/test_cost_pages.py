"""Plant Aladdin V2 module: workbook seed pages and fixed synapse-prd.pbi table names."""

import pytest

from modules import get_dashboard_page
from modules.aladdin_v2 import cc_actuals, finance_live, scrap


def test_kob_blocks_returns_workbook_seed_without_warehouse():
    payload = get_dashboard_page("aladdin-v2", "blocks", params={"plant": "kob"})
    assert payload["plant"]["id"] == "kob"
    assert payload["blocks"]
    assert all(b.get("source") == "workbook" for b in payload["blocks"])
    assert "live_error" not in payload.get("source", {})


def test_unknown_cost_page_raises_key_error():
    with pytest.raises(KeyError):
        get_dashboard_page("aladdin-v2", "not-a-page", params={"plant": "kob"})


def test_synapse_prd_pbi_literals_are_fixed():
    expected = (
        cc_actuals.FACT,
        cc_actuals.DIM_PERIOD,
        cc_actuals.HIERARCHY,
        cc_actuals.CC_HIERARCHY,
        finance_live.PC_TABLE,
        finance_live.COPA_TABLE,
        scrap.WASTE,
        scrap.REASONS,
        scrap.PP_SCRAP,
        scrap.DECLASS,
    )
    for table in expected:
        assert table.startswith("`synapse-prd`.pbi.")
    assert "GOVERNANCE_CATALOG" not in cc_actuals.__dict__
    assert "GOVERNANCE_CATALOG" not in finance_live.__dict__
    assert "GOVERNANCE_CATALOG" not in scrap.__dict__


def test_scrap_ai_json_ignores_text_after_the_object():
    from modules.aladdin_v2.scrap_ai import _json

    reply = 'Here you go:\n```json\n{"themes": [{"title": "Edge {damage}"}], "projects": []}\n```\nNote: {see above}'
    assert _json(reply) == {"themes": [{"title": "Edge {damage}"}], "projects": []}


def test_scrap_ai_json_without_an_object_is_unavailable():
    import pytest

    from modules.aladdin_v2.cc_actuals import LiveUnavailable
    from modules.aladdin_v2.scrap_ai import _json

    with pytest.raises(LiveUnavailable):
        _json("no json here")


def test_scrap_ai_reads_text_blocks_and_skips_reasoning():
    from modules.aladdin_v2.scrap_ai import _text_of

    blocks = [{"type": "reasoning", "summary": [{"type": "summary_text", "text": "", "signature": "x"}]},
              {"type": "text", "text": '{"themes": [], "projects": []}'}]
    assert _text_of(blocks) == '{"themes": [], "projects": []}'
    assert _text_of("plain") == "plain"
