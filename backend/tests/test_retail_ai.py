"""Tests for YAML-driven Retail AI ontology, semantic model, query engine, and routes."""

from __future__ import annotations

import pytest

from modules.retail_ai.query_engine import (
    QueryResult,
    RetailQueryError,
    _SWRCache,
    _check_acyclic,
    _coerce_params,
    load_bundle,
    validate_bundle,
    validate_ontology,
)


def test_ontology_and_bundle_valid():
    bundle = load_bundle(force=True)
    assert validate_ontology(bundle) == []
    assert validate_bundle(bundle) == []
    assert set(bundle["persona_order"]) == {"exec", "kam", "lead", "ds"}
    assert len(bundle["metric_views"]) == 4


def test_lineage_cycle_detection():
    errs = _check_acyclic(["a", "b", "c"], [("a", "b"), ("b", "c"), ("c", "a")])
    assert errs
    assert _check_acyclic(["a", "b", "c"], [("a", "b"), ("b", "c")]) == []


def test_all_persona_yaml_files_have_kpis_and_home():
    bundle = load_bundle()
    for key in ("exec", "kam", "lead", "ds"):
        p = bundle["personas"][key]
        assert p["home_page"] in p["nav_pages"]
        assert len(p["kpis"]) >= 4


def test_param_coercion_and_validation():
    qdef = {
        "params": {
            "customer_id": {"type": "string", "required": True},
            "limit": {"type": "int", "default": 20, "min": 1, "max": 100},
        }
    }
    resolved, items = _coerce_params(qdef, {"customer_id": " 1014860 ", "limit": 500})
    assert resolved == {"customer_id": "1014860", "limit": 100}
    assert len(items) == 2

    with pytest.raises(RetailQueryError):
        _coerce_params(qdef, {"limit": 10})

    with pytest.raises(RetailQueryError):
        _coerce_params(qdef, {"customer_id": "   "})

    with pytest.raises(RetailQueryError):
        _coerce_params(qdef, {"customer_id": "123", "limit": "not-an-int"})


def test_swr_cache_states_and_invalidation():
    cache = _SWRCache(max_entries=2)
    sample = QueryResult(
        query_id="portfolio_kpi",
        dataset="mart_portfolio_kpi",
        uc_name="harshith_r.gold.mart_portfolio_kpi",
        columns=["customers_scored"],
        rows=[{"customers_scored": 1929}],
        cached=False,
        stale=False,
        query_ms=100,
        truncated=False,
    )
    assert cache.get("portfolio_kpi|wh|a") == (None, "miss")
    cache.set("portfolio_kpi|wh|a", sample, soft_ttl_s=60, hard_ttl_s=120)
    res, state = cache.get("portfolio_kpi|wh|a")
    assert state == "hit"
    assert res == sample

    cache.set("portfolio_kpi|wh|b", sample, soft_ttl_s=-1, hard_ttl_s=60)
    _res2, state2 = cache.get("portfolio_kpi|wh|b")
    assert state2 == "stale"

    assert cache.invalidate_prefix("portfolio_kpi|") == 2
    assert cache.get("portfolio_kpi|wh|a") == (None, "miss")


def test_retail_ai_blueprint_registered_in_flask():
    import app as hub_app

    rules = {r.rule for r in hub_app.app.url_map.iter_rules()}
    expected = {
        "/api/modules/retail-ai/meta",
        "/api/modules/retail-ai/warmup",
        "/api/modules/retail-ai/pages/command",
        "/api/modules/retail-ai/pages/segments",
        "/api/modules/retail-ai/pages/worklist",
        "/api/modules/retail-ai/pages/c360",
        "/api/modules/retail-ai/pages/c360/<customer_id>",
        "/api/modules/retail-ai/pages/review",
        "/api/modules/retail-ai/review/<customer_id>",
        "/api/modules/retail-ai/pages/playbooks",
        "/api/modules/retail-ai/pages/model",
        "/api/modules/retail-ai/pages/agentops",
        "/api/modules/retail-ai/pages/audit",
        "/api/modules/retail-ai/pages/data-lineage",
    }
    assert expected.issubset(rules)
