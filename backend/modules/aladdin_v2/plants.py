"""Plant registry for the cost pages: one place for every per-plant constant.

Each plant has a workbook seed (``seed/<plant>_blocks.json``, the baseline and
fallback) and, when its Databricks scope has been reconciled, a live scope plus
a mapping file (``mapping/<plant>.json``) that ties workbook items to cost
centres, material groups and P&L lines. Adding a plant is an entry here plus a
mapping file; no page code changes.

Scope values are constants (never request input), so the SQL builders inline them.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).parent
SEED_DIR = HERE / "seed"
MAPPING_DIR = HERE / "mapping"
DEFAULT_PLANT = "delfzijl"


@dataclass(frozen=True)
class LiveScope:
    """Filters that reproduce the plant workbook from synapse-prd.pbi."""

    company_key: int  # cost-centre fact and COPA `Company Key`
    controlling_area: str
    currency_type: str  # company-code currency (cost centres, COPA)
    pc_plant: str  # product-costing `Plant` (Delfzijl: 7461, not the company code 7460)
    pc_currency_type: str  # product-costing currency type (20 = group EUR)
    fiscal_year: str
    fiscal_variant: str  # K4 = calendar year + 4 special periods
    month_from: str
    month_to: str
    cc_like: str  # cost-centre pattern for the plant


@dataclass(frozen=True)
class Plant:
    id: str
    name: str
    seed: str
    mapping: str | None = None
    scope: LiveScope | None = None

    @property
    def live(self) -> bool:
        return self.scope is not None and self.mapping is not None


PLANTS: dict[str, Plant] = {
    "delfzijl": Plant(
        id="delfzijl",
        name="Delfzijl (NL)",
        seed="delfzijl_blocks.json",
        mapping="delfzijl.json",
        scope=LiveScope(
            company_key=39,
            controlling_area="1000",
            currency_type="10",
            pc_plant="7461",
            pc_currency_type="20",
            fiscal_year="2025",
            fiscal_variant="K4",
            month_from="001",
            month_to="016",
            cc_like="7460%",
        ),
    ),
    # Workbook only until its Databricks scope is reconciled (product costing diverged 4x).
    "kob": Plant(id="kob", name="KOB (BE)", seed="kob_blocks.json"),
}


def plant_ids() -> tuple[str, ...]:
    return tuple(PLANTS)


def get(plant: str | None) -> Plant:
    """Registry entry for ``plant`` (default plant when empty). KeyError when unknown."""
    return PLANTS[(plant or DEFAULT_PLANT).lower()]


def plant_list() -> list[dict]:
    return [{"id": p.id, "name": p.name, "live": p.live} for p in PLANTS.values()]


@lru_cache(maxsize=None)
def seed(plant: str) -> dict:
    return json.loads((SEED_DIR / PLANTS[plant].seed).read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def mapping(plant: str) -> dict:
    """The plant's mapping file, or {} when it has none."""
    name = PLANTS[plant].mapping
    if not name:
        return {}
    return json.loads((MAPPING_DIR / name).read_text(encoding="utf-8"))
