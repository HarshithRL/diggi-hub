import json
from types import SimpleNamespace

import httpx
import pytest

from agent_server.backend_client import STILL_LOADING, BackendAuthError, BackendClient
from agent_server.graph.context import AgentContext, parse_snapshot
from agent_server.packs.aladdin_v2 import summarize, tools
from agent_server.packs.aladdin_v2.pack import ALADDIN_V2_PACK

from .fakes import FakeBackend, cockpit_payload, scrap_payload

def runtime(page=None, backend=None, token="tok-1"):
    snapshot = parse_snapshot(page, module_id="aladdin-v2", pages=ALADDIN_V2_PACK.pages) if page else None
    ctx = AgentContext(email="a@etex.com", module_id="aladdin-v2", conversation_id="cv_x", page=snapshot, token=token,
                       backend=backend or FakeBackend())
    return SimpleNamespace(context=ctx)


async def call(tool, rt, **kwargs):
    return await tool.coroutine(rt, **kwargs)


@pytest.mark.asyncio
async def test_current_page_rebuilds_from_server_and_ignores_visible():
    be = FakeBackend()
    rt = runtime({"module_id": "aladdin-v2", "page_id": "cockpit", "plant": "delfzijl", "ui": {"range": "latest"},
                  "visible": {"total_cogs": 1}}, be)
    content, artifact = await call(tools.get_current_page, rt)
    body = json.loads(content)
    assert body["total_cogs_eur"] == 61_250_000.0
    assert body["periods_shown"] == ["Jun"]
    assert be.calls == [{"module": "aladdin-v2", "page": "cockpit", "token": "tok-1", "params": {"plant": "delfzijl"},
                         "slow": False}]
    assert artifact["sources"] == [{"label": "Cockpit · Delfzijl", "to": "/aladdin-v2?plant=delfzijl"}]
    assert artifact["table"]["head"][0] == "Alert"


@pytest.mark.asyncio
async def test_current_page_downtime_and_demo_report_a_gap_without_calling_backend():
    be = FakeBackend()
    content, _ = await call(tools.get_current_page, runtime({"module_id": "aladdin-v2", "page_id": "downtime"}, be))
    assert json.loads(content)["available"] is False
    assert "dbx_fact_oee_downtime" in json.loads(content)["error"]
    content, _ = await call(tools.get_current_page,
                            runtime({"module_id": "aladdin-v2", "page_id": "scrap", "ui": {"demo": True}}, be))
    assert "demo" in json.loads(content)["error"]
    assert be.calls == []


@pytest.mark.asyncio
async def test_unknown_plant_is_a_tool_error():
    with pytest.raises(ValueError, match="Known plants"):
        await call(tools.get_cockpit, runtime(), plant="mars")


@pytest.mark.asyncio
async def test_plant_defaults_to_the_page_then_delfzijl():
    be = FakeBackend()
    await call(tools.get_scrap_pareto, runtime({"module_id": "aladdin-v2", "page_id": "scrap", "plant": "kob"}, be))
    await call(tools.get_scrap_pareto, runtime(None, be))
    assert [c["params"]["plant"] for c in be.calls] == ["kob", "delfzijl"]


@pytest.mark.asyncio
async def test_savings_focus_picks_the_table_and_keeps_sources():
    be = FakeBackend()
    content, art = await call(tools.get_savings_opportunities, runtime(backend=be))
    assert art["table"]["head"][0] == "Category"
    assert [c["category"] for c in json.loads(content)["categories"]] == ["A", "B", "C"]
    _, art = await call(tools.get_savings_opportunities, runtime(backend=be), focus="projects")
    assert art["table"]["head"][0] == "Rank"
    assert any("Targets 2026" in s["label"] for s in art["sources"])


@pytest.mark.asyncio
async def test_ai_projects_use_the_slow_timeout_and_have_no_table():
    be = FakeBackend()
    content, art = await call(tools.get_improvement_projects, runtime(backend=be))
    assert be.calls[0]["slow"] is True and be.calls[0]["page"] == "scrap_ai"
    assert json.loads(content)["projects"][0]["first_action"] == "Audit guides"
    assert art["table"] is None


@pytest.mark.asyncio
async def test_comments_pass_filters_and_clamp_limit():
    be = FakeBackend()
    await call(tools.get_scrap_comments, runtime(backend=be), level1_code="TBS", level2_code="01", limit=99)
    assert be.calls[0]["params"] == {"plant": "delfzijl", "level1": "TBS", "level2": "01", "limit": 25}


@pytest.mark.asyncio
async def test_auth_error_propagates():
    with pytest.raises(BackendAuthError):
        await call(tools.get_cockpit, runtime(backend=FakeBackend(deny=True)))


def test_summaries_fit_the_budget_and_keep_lineage():
    big = scrap_payload()
    big["level1"] = big["level1"] * 200
    content, _ = summarize.scrap(big)
    assert len(content) <= summarize.MAX_CHARS
    content, _ = summarize.cockpit(cockpit_payload())
    assert json.loads(content)["series"][0]["source"] == "databricks"
    kob = {"plant": {"id": "kob", "name": "KOB (BE)"}, "live": False, "source": {"kind": "workbook"},
           "gaps": [{"name": "SFC waste", "status": "no live scope yet", "detail": "x"}]}
    content, _ = summarize.scrap(kob)
    assert json.loads(content)["available"] is False


def test_compact_truncates_lists_and_flags_it():
    text = summarize.compact({"rows": list(range(5000))}, limit=500)
    assert len(text) <= 500 and json.loads(text)["truncated"] is True


@pytest.mark.asyncio
async def test_backend_client_forwards_token_and_maps_errors():
    seen = {}

    def handler(request: httpx.Request):
        seen["token"] = request.headers.get("X-Forwarded-Access-Token")
        seen["url"] = str(request.url)
        page = request.url.path.rsplit("/", 1)[-1]
        if page == "denied":
            return httpx.Response(401, json={"error": "expired"})
        if page == "missing":
            return httpx.Response(404, json={"error": "Unknown dashboard page"})
        if page == "slow":
            raise httpx.ReadTimeout("slow", request=request)
        return httpx.Response(200, json={"ok": True})

    client = BackendClient("http://backend", transport=httpx.MockTransport(handler))
    assert await client.page("aladdin-v2", "scrap", token="tok", params={"plant": "delfzijl", "x": None}) == {"ok": True}
    assert seen["token"] == "tok" and seen["url"].endswith("/api/modules/aladdin-v2/dashboard/pages/scrap?plant=delfzijl")
    assert (await client.page("aladdin-v2", "missing", token=None))["available"] is False
    assert (await client.page("aladdin-v2", "slow", token=None))["error"] == STILL_LOADING
    with pytest.raises(BackendAuthError, match="expired"):
        await client.page("aladdin-v2", "denied", token="tok")
    await client.aclose()
