# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # Northvale synthetic data: bronze CSV files in a Unity Catalog volume
# MAGIC
# MAGIC Generates the raw source extracts for the DS-001 churn and retention project and writes them as **CSV** to a volume.
# MAGIC
# MAGIC | Step | What happens |
# MAGIC |---|---|
# MAGIC | 1 | Set catalog, schema and volume in the widgets above (required, no defaults) |
# MAGIC | 2 | Schema and volumes are created if missing |
# MAGIC | 3 | The generator simulates 2,400 customers month by month (driver-side numpy, about 3 to 5 minutes) |
# MAGIC | 4 | CSV files are copied to `/Volumes/<catalog>/<schema>/<raw volume>/northvale/bronze/<system>/<table>/` |
# MAGIC | 5 | The hidden answer key goes to a **separate** volume so bronze ingest can never read it |
# MAGIC | 6 | PySpark reads the CSVs back and checks row counts, keys and the churn stories |
# MAGIC
# MAGIC **Why the generator runs on the driver.** Each customer's history is a causal chain (a late delivery raises a ticket, a defective batch raises a quality case, then the customer may leave). That needs stateful month-by-month simulation, which is simpler and fully reproducible on one node. The volume is small (about 400 MB). Spark is used for the read-back checks and for everything downstream.
# MAGIC
# MAGIC All data is synthetic. Northvale Building Solutions is a fictional company.

# COMMAND ----------



# COMMAND ----------

# ---- fixed locations ----
CATALOG = "harshith_r"
SCHEMA  = "bronze"
RAW_VOL = "landing"        # /Volumes/harshith_r/bronze/landing
KEY_VOL = "answer_key"     # separate volume for the hidden ground truth

RAW_ROOT = f"/Volumes/{CATALOG}/{SCHEMA}/{RAW_VOL}/northvale"
KEY_ROOT = f"/Volumes/{CATALOG}/{SCHEMA}/{KEY_VOL}/northvale"
print("Bronze CSV  ->", RAW_ROOT + "/bronze")
print("Answer key  ->", KEY_ROOT)

# ---- run settings (later cells still read these widgets) ----
dbutils.widgets.text("seed", "20261219", "Seed")
dbutils.widgets.text("customers", "2400", "Customers")
dbutils.widgets.text("start", "2021-01-01", "Start date")
dbutils.widgets.text("end", "2026-11-30", "End date (extract date)")
dbutils.widgets.text("volume_scale", "1.0", "Order volume scale")
dbutils.widgets.dropdown("inject_defects", "true", ["true", "false"], "Inject data defects")
dbutils.widgets.dropdown("overwrite", "true", ["true", "false"], "Overwrite existing run")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Generator code
# MAGIC Same code as `northvale_bronze_generator.py` (version shown in `GEN_VERSION`). Only numpy and pandas are needed, both preinstalled on Databricks.

# COMMAND ----------

"""
Northvale Building Solutions - synthetic BRONZE data generator (DS-001 churn hackathon)

Writes raw, source-shaped files for five source systems plus one external feed:
  erp/        customers, products, plants, price_events, sales_orders, sales_order_lines, invoices, payments
  crm/        accounts, users, account_owner_history, interactions, quotes
  logistics/  deliveries
  quality/    cases
  service/    tickets
  ext/        market_index
and, OUTSIDE the bronze tree:
  _answer_key/churn_truth.csv   hidden ground truth (never a model feature)
  _manifest.json                seed, config, generator version, row counts, file list, self-checks

Everything is simulated customer by customer, month by month, so records are causally linked:
an order line ships from a real plant, a late delivery can cause a service ticket, a defective
batch can cause a quality case, and those events can lead the customer to leave.

All data is synthetic. No real customers, people or companies.

Usage:
  python northvale_bronze_generator.py --out ./northvale_raw
  python northvale_bronze_generator.py --out /Volumes/<catalog>/retain_ai/raw --customers 2400 --seed 7
  python northvale_bronze_generator.py --no-defects        # clean files, for debugging
Only numpy and pandas are required.
"""

import argparse
import calendar
import hashlib
import json
import os
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

GEN_VERSION = "1.0.0"


# --------------------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------------------
@dataclass
class Config:
    seed: int = 20261219
    start: str = "2021-01-01"
    end: str = "2026-11-30"          # last day of data ("extract date")
    n_customers: int = 2400
    volume_scale: float = 1.0        # multiplies order frequency (scale up for a bigger demo)
    defects: bool = True             # inject realistic data quality issues
    out: str = "./northvale_raw"


# --------------------------------------------------------------------------------------
# Reference data: geography, plants, portfolio
# --------------------------------------------------------------------------------------
REGIONS = {
    "DACH": (["DE", "AT", "CH"], [0.75, 0.15, 0.10]),
    "BENELUX": (["NL", "BE"], [0.6, 0.4]),
    "FRANCE": (["FR"], [1.0]),
    "IBERIA": (["ES", "PT"], [0.8, 0.2]),
    "NORDICS": (["SE", "NO", "DK"], [0.5, 0.25, 0.25]),
    "CEE": (["PL", "CZ", "HU"], [0.6, 0.25, 0.15]),
}
REGION_WEIGHTS = {"DACH": 0.28, "FRANCE": 0.18, "BENELUX": 0.14, "CEE": 0.16, "IBERIA": 0.12, "NORDICS": 0.12}
SALES_ORG = {"DE": "NV10", "AT": "NV11", "CH": "NV12", "NL": "NV20", "BE": "NV21", "FR": "NV30", "ES": "NV40",
             "PT": "NV41", "SE": "NV50", "NO": "NV51", "DK": "NV52", "PL": "NV60", "CZ": "NV61", "HU": "NV62"}
LEGAL_SUFFIX = {"DE": "GmbH", "AT": "GmbH", "CH": "AG", "NL": "B.V.", "BE": "BV", "FR": "SAS", "ES": "S.L.",
                "PT": "Lda", "SE": "AB", "NO": "AS", "DK": "ApS", "PL": "Sp. z o.o.", "CZ": "s.r.o.", "HU": "Kft."}

PLANTS = [  # plant_code, name, country, region, capacity_index
    ("P-DE01", "Hanover Works", "DE", "DACH", 1.2),
    ("P-DE02", "Leipzig Insulation", "DE", "DACH", 1.0),
    ("P-NL01", "Eindhoven Works", "NL", "BENELUX", 0.9),
    ("P-FR01", "Lyon Interior", "FR", "FRANCE", 1.0),
    ("P-FR02", "Lille Roofing and Facade", "FR", "FRANCE", 0.9),
    ("P-ES01", "Zaragoza Facade", "ES", "IBERIA", 0.8),
    ("P-SE01", "Orebro Insulation", "SE", "NORDICS", 0.7),
    ("P-PL01", "Poznan Works", "PL", "CEE", 1.1),
    ("P-PL02", "Katowice Insulation", "PL", "CEE", 0.9),
]
PLANT_REGION = {p[0]: p[3] for p in PLANTS}

DIVISIONS = {  # code: (name, plants, [(category code, name, unit, price range EUR/unit, std margin)])
    "INT": ("Interior Systems", ["P-DE01", "P-FR01", "P-PL01", "P-NL01"], [
        ("PLB", "Plasterboard", "M2", (3.5, 9.0), 0.24), ("CEI", "Ceiling tiles", "M2", (8.0, 25.0), 0.31),
        ("MFR", "Metal framing", "M", (1.2, 4.5), 0.18), ("JNT", "Jointing compounds", "KG", (0.9, 2.8), 0.36)]),
    "INS": ("Insulation", ["P-DE02", "P-SE01", "P-PL02"], [
        ("MWL", "Mineral wool", "M2", (2.5, 11.0), 0.22), ("PIR", "PIR boards", "M2", (9.0, 28.0), 0.27),
        ("TEC", "Technical insulation", "M", (6.0, 40.0), 0.33)]),
    "FAC": ("Facade and Cladding", ["P-ES01", "P-FR02", "P-DE01"], [
        ("FCP", "Fibre cement panels", "M2", (22.0, 65.0), 0.29), ("ETI", "Render and ETICS", "M2", (14.0, 38.0), 0.26),
        ("RSC", "Rainscreen systems", "M2", (35.0, 90.0), 0.32)]),
    "ROF": ("Roofing and Waterproofing", ["P-FR02", "P-PL01", "P-NL01", "P-ES01"], [
        ("TIL", "Roof tiles", "PC", (0.8, 2.6), 0.25), ("BIT", "Bitumen membranes", "M2", (4.0, 12.0), 0.23),
        ("ACC", "Underlays and accessories", "PC", (2.0, 30.0), 0.38)]),
}
DIV_CODES = list(DIVISIONS)
FAMILY_WORDS = ["Standard", "Pro", "Max", "Eco", "Fire", "Acoustic", "Moist", "Light", "Plus", "Select", "Core", "Edge"]

# customer types: count share of 2,400, orders/month, mean order value EUR, lines/order,
# payment terms, base pay delay, quote share, division affinity prior, monthly random churn hazard
CUSTOMER_TYPES = {
    "NAT_DIST": dict(label="National distributor", n=150, rate=6.0, basket=25000, lines=5.0, terms=60, paydelay=4,
                     quote=0.20, prior=[3, 3, 2, 2], hazard=0.0015, sens=0.20),
    "REG_MERCH": dict(label="Regional merchant", n=600, rate=4.0, basket=7500, lines=3.5, terms=45, paydelay=6,
                      quote=0.30, prior=[2, 2, 1, 1.5], hazard=0.0033, sens=0.25),
    "INSTALLER": dict(label="Installer and contractor", n=1000, rate=3.0, basket=3500, lines=2.2, terms=30, paydelay=9,
                      quote=0.45, prior=[0.6, 0.5, 0.4, 0.5], hazard=0.0050, sens=0.40),
    "PREFAB_OEM": dict(label="Prefab and OEM", n=200, rate=2.5, basket=12000, lines=2.5, terms=45, paydelay=5,
                       quote=0.55, prior=[1, 1.5, 0.8, 0.3], hazard=0.0028, sens=0.25),
    "RETAIL": dict(label="Retail chain", n=70, rate=4.0, basket=24000, lines=6.0, terms=60, paydelay=3,
                   quote=0.05, prior=[3, 2, 0.5, 2], hazard=0.0010, sens=0.10),
    "LARGE_CONTR": dict(label="Large contractor", n=230, rate=2.5, basket=14400, lines=3.0, terms=60, paydelay=7,
                        quote=0.70, prior=[1.5, 1.2, 1.5, 0.8], hazard=0.0036, sens=0.30),
    "EXPORT": dict(label="Export agent", n=150, rate=1.6, basket=12500, lines=3.0, terms=45, paydelay=10,
                   quote=0.50, prior=[1, 1.5, 1, 1], hazard=0.0042, sens=0.25),
}
TYPE_VARIANTS = {  # spelling variants found in CRM (defect injection)
    "National distributor": ["national distributor", "Nat. Distributor", "DISTRIBUTOR (NAT)"],
    "Regional merchant": ["regional merchant", "Merchant - regional", "REG MERCHANT"],
    "Installer and contractor": ["installer", "Installer/Contractor", "INSTALLER & CONTRACTOR"],
    "Prefab and OEM": ["prefab/oem", "OEM", "Prefab & OEM"],
    "Retail chain": ["retail", "Retail Chain", "DIY retail"],
    "Large contractor": ["large contractor", "Contractor (large)", "LARGE CONTR."],
    "Export agent": ["export", "Export Agent", "EXP AGENT"],
}
TIER_CONTACTS = {"STRATEGIC": 3.0, "KEY": 1.5, "CORE": 0.6, "TAIL": 0.2}  # CRM contacts per month

SEASON = {  # monthly demand factor, Jan..Dec
    "NORDICS": [0.60, 0.65, 0.85, 1.00, 1.15, 1.20, 1.05, 1.10, 1.15, 1.10, 0.95, 0.70],
    "FRANCE": [0.80, 0.85, 1.00, 1.05, 1.10, 1.10, 0.90, 0.60, 1.10, 1.10, 1.00, 0.80],
    "IBERIA": [0.85, 0.90, 1.00, 1.05, 1.10, 1.05, 0.90, 0.60, 1.10, 1.10, 1.00, 0.85],
    "DEFAULT": [0.80, 0.85, 1.00, 1.05, 1.10, 1.10, 0.95, 0.85, 1.10, 1.10, 1.00, 0.80],
}

# --------------------------------------------------------------------------------------
# Churn stories (see the company spec). Dates are fixed so the demo is repeatable.
# --------------------------------------------------------------------------------------
S1_PLANT, S1_FROM, S1_TO = "P-NL01", date(2025, 3, 3), date(2025, 5, 16)           # plant outage
S2_DATE, S2_DIV, S2_REGIONS, S2_PCT = date(2024, 9, 1), "INS", {"DACH", "BENELUX"}, 9.0  # price increase
S3_PLANT, S3_CAT, S3_FROM, S3_TO = "P-ES01", "FCP", date(2025, 6, 10), date(2025, 7, 5)  # defective batch
S4_LEAVES = [date(2024, 4, 15), date(2025, 1, 20), date(2025, 10, 6)]                   # account managers leave
S4_VACANCY_MONTHS = 4
S5_DATE, S5_REGION, S5_TYPES, S5_SHARE, S5_DECAY = date(2025, 4, 1), "CEE", {"REG_MERCH", "INSTALLER"}, 0.40, 0.94
S6_COUNTRY, S6_FROM, S6_TO, S6_DEPTH = "FR", date(2025, 1, 1), date(2025, 12, 31), 0.25  # housing slowdown (no churn)
LATE_DRIFT_FROM = date(2026, 3, 1)  # gradual rise in late deliveries across all plants (population change)


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------
def month_starts(start: date, end: date) -> list[date]:
    out, d = [], date(start.year, start.month, 1)
    while d <= end:
        out.append(d)
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out


def add_months(d: date, n: int) -> date:
    y, m = d.year + (d.month - 1 + n) // 12, (d.month - 1 + n) % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def iso(d):
    return d.isoformat() if d is not None else None


def to_dt(s: pd.Series) -> pd.Series:
    """Parse the date formats the sources use (works on pandas 1.5 and 2.x)."""
    s = s.astype(str)
    out = pd.to_datetime(s.str[:19], format="%Y-%m-%dT%H:%M:%S", errors="coerce")
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%m/%d/%Y %H:%M"):
        out = out.fillna(pd.to_datetime(s, format=fmt, errors="coerce"))
    return out


class Ids:
    """Monotonic business keys per entity, formatted like source systems do."""

    def __init__(self):
        self.c = {}

    def next(self, key: str, fmt: str, start: int = 1) -> str:
        self.c[key] = self.c.get(key, start - 1) + 1
        return fmt.format(self.c[key])


# --------------------------------------------------------------------------------------
# Generator
# --------------------------------------------------------------------------------------
class Generator:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.rng = np.random.default_rng(cfg.seed)
        self.start = date.fromisoformat(cfg.start)
        self.end = date.fromisoformat(cfg.end)
        self.months = month_starts(self.start, self.end)
        self.ids = Ids()
        self.rows: dict[str, list] = {k: [] for k in [
            "erp_sales_orders", "erp_sales_order_lines", "erp_invoices", "erp_payments", "crm_interactions",
            "crm_quotes", "logistics_deliveries", "quality_cases", "service_tickets"]}
        self.truth: list[dict] = []

    # ---------------- reference data ----------------
    def build_reference(self):
        rng = self.rng
        self.plants = pd.DataFrame(PLANTS, columns=["plant_code", "plant_name", "country", "region", "capacity_index"])

        prods, fams = [], []
        mat_no = 400000
        for dcode, (dname, dplants, cats) in DIVISIONS.items():
            for ccode, cname, unit, (lo, hi), margin in cats:
                words = rng.choice(FAMILY_WORDS, 4, replace=False)
                for fi, w in enumerate(words):
                    fcode = f"{ccode}{fi + 1}"
                    nplants = int(rng.integers(1, 4))
                    fplants = list(rng.choice(dplants, min(nplants, len(dplants)), replace=False))
                    if ccode == S3_CAT and S3_PLANT not in fplants:  # S3 needs fibre cement made in Zaragoza
                        fplants[0] = S3_PLANT
                    fams.append(dict(family_code=fcode, division=dcode, category=ccode, plants=fplants))
                    for _ in range(int(rng.choice([3, 3, 4, 4, 4]))):
                        mat_no += int(rng.integers(1, 40))
                        price = round(float(rng.uniform(lo, hi)), 2)
                        prods.append(dict(material_no=f"M{mat_no}", description=f"{cname} {w} {fcode}-{mat_no % 1000:03d}",
                                          division_code=dcode, division_name=dname, category_code=ccode,
                                          category_name=cname, family_code=fcode, base_unit=unit,
                                          list_price_eur_2021=price, std_margin_pct=round(margin + rng.normal(0, 0.03), 3),
                                          producing_plants="|".join(fplants), created_on="2015-01-01", status="ACTIVE"))
        self.products = pd.DataFrame(prods)
        self.families = pd.DataFrame(fams)
        self.fam_materials = {f: g["material_no"].tolist() for f, g in self.products.groupby("family_code")}
        self.mat_info = self.products.set_index("material_no")[
            ["division_code", "category_code", "family_code", "base_unit", "list_price_eur_2021", "std_margin_pct"]
        ].to_dict("index")

        # price events: yearly list increases, 2022 energy surcharge, S2
        ev = []
        for y in range(self.start.year, self.end.year + 1):
            for d in DIV_CODES:
                for r in REGIONS:
                    if date(y, 1, 1) > self.start:
                        ev.append((date(y, 1, 1), d, r, round(float(rng.uniform(1.5, 4.0)), 1), "Annual list price review"))
        for d in ["INS", "INT"]:
            for r in REGIONS:
                ev.append((date(2022, 4, 1), d, r, 8.0, "Energy surcharge"))
        for r in S2_REGIONS:
            ev.append((S2_DATE, S2_DIV, r, S2_PCT, "Insulation price increase"))
        ev.sort(key=lambda x: x[0])
        self.price_events = pd.DataFrame(
            [dict(price_event_id=f"PE{i + 1:05d}", effective_date=iso(e[0]), division_code=e[1], region=e[2],
                  change_pct=e[3], reason=e[4], approved_by="Pricing Committee") for i, e in enumerate(ev)])
        # cumulative price index per (division, region) by month
        self.price_idx = {}
        for d in DIV_CODES:
            for r in REGIONS:
                sub = [e for e in ev if e[1] == d and e[2] == r]
                for m in self.months:
                    f = 1.0
                    for e in sub:
                        if e[0] <= m:
                            f *= 1 + e[3] / 100
                    self.price_idx[(d, r, m)] = f

        # market index per country-month (construction activity, 100 = 2021 average)
        mi, self.market = [], {}
        for r, (countries, _) in REGIONS.items():
            for c in countries:
                level = 100.0
                for m in self.months:
                    level = 100 + 0.85 * (level - 100) + rng.normal(0, 1.5)
                    v = level
                    if date(2023, 1, 1) <= m <= date(2023, 12, 1):  # rate-driven slowdown, all countries
                        v *= 0.95
                    if c == S6_COUNTRY and S6_FROM <= m <= S6_TO:   # S6 housing slowdown
                        ramp = min(1.0, (m.month) / 3)
                        v *= 1 - S6_DEPTH * ramp
                    self.market[(c, m)] = v / 100
                    mi.append(dict(country=c, month=m.strftime("%Y-%m"), construction_index=round(v, 1),
                                   source="Synthetic national statistics feed", published_on=iso(add_months(m, 1))))
        self.market_index = pd.DataFrame(mi)

        # account managers: about one per 40 customers, by region
        ams = []
        for r, w in REGION_WEIGHTS.items():
            for _ in range(max(3, int(round(self.cfg.n_customers * w / 40)))):
                ams.append(dict(am_id=self.ids.next("am", "AM{:04d}", 101), region=r,
                                team=f"{r} Sales", hire_date=iso(date(int(rng.integers(2008, 2021)), int(rng.integers(1, 13)), 1)),
                                leave_date=None))
        self.ams = ams
        for i, a in enumerate(ams):
            a["am_name"] = f"Account Manager {i + 1:03d}"

    # ---------------- customers ----------------
    def build_customers(self):
        rng, cfg = self.rng, self.cfg
        total_n = sum(t["n"] for t in CUSTOMER_TYPES.values())
        custs = []
        regions = list(REGION_WEIGHTS)
        rw = np.array([REGION_WEIGHTS[r] for r in regions])
        syll = ["Nor", "Bel", "Sta", "Ver", "Kra", "Mol", "Ter", "Alp", "Bal", "Cor", "Del", "Fen", "Gra", "Hol",
                "Lun", "Mar", "Ost", "Pol", "Rho", "Sil", "Tal", "Vik", "Wes", "Zan"]
        tails = ["ma", "dex", "bau", "ton", "vik", "ra", "lo", "nex", "ström", "berg", "mont", "ova", "ica", "line"]
        kinds = {"NAT_DIST": "Building Supplies", "REG_MERCH": "Bouwmaterialen Trade", "INSTALLER": "Installations",
                 "PREFAB_OEM": "Prefab Systems", "RETAIL": "Home and Garden", "LARGE_CONTR": "Construction",
                 "EXPORT": "Trading"}
        parent_groups = {"NAT_DIST": [f"G{100 + i}" for i in range(30)], "RETAIL": [f"G{200 + i}" for i in range(10)]}
        for tcode, t in CUSTOMER_TYPES.items():
            n = int(round(t["n"] * cfg.n_customers / total_n))
            for _ in range(n):
                region = str(rng.choice(regions, p=rw / rw.sum()))
                countries, cw = REGIONS[region]
                country = str(rng.choice(countries, p=cw))
                size = float(rng.lognormal(0, 0.7))
                onboard = (date(int(rng.integers(2005, 2021)), int(rng.integers(1, 13)), int(rng.integers(1, 28)))
                           if rng.random() < 0.75 else self.start + timedelta(days=int(rng.integers(0, (self.end - self.start).days - 365))))
                aff = rng.dirichlet(np.array(t["prior"]))
                custs.append(dict(
                    type=tcode, region=region, country=country, size=size, onboard=onboard, aff=aff,
                    name=f"{rng.choice(syll)}{rng.choice(tails)} {kinds[tcode]} {LEGAL_SUFFIX[country]}",
                    parent=(str(rng.choice(parent_groups[tcode])) if tcode in parent_groups else None),
                    rebate=bool(rng.random() < {"NAT_DIST": 0.6, "RETAIL": 0.8, "REG_MERCH": 0.3}.get(tcode, 0.05)),
                    exp_value=t["rate"] * t["basket"] * size * 12,
                ))
        rng.shuffle(custs)
        vals = np.array([c["exp_value"] for c in custs])
        q97, q85, q50 = np.quantile(vals, [0.97, 0.85, 0.50])
        ams_by_region = {r: [a for a in self.ams if a["region"] == r] for r in REGION_WEIGHTS}
        for i, c in enumerate(custs):
            c["erp_no"] = f"{1000000 + i * 7 + int(rng.integers(0, 7))}"
            c["crm_id"] = f"ACC-{20000 + i:05d}"
            v = c["exp_value"]
            c["tier"] = "STRATEGIC" if v >= q97 else "KEY" if v >= q85 else "CORE" if v >= q50 else "TAIL"
            c["am"] = ams_by_region[c["region"]][int(rng.integers(0, len(ams_by_region[c["region"]])))]["am_id"]
            # preferred families per division (customers do not buy everything)
            c["fams"] = {d: list(rng.choice(self.families.loc[self.families.division == d, "family_code"],
                                            size=int(rng.integers(2, 6)), replace=False)) for d in DIV_CODES}
            # plant per family: a plant in the customer's region if it makes the family, else the first one
            c["fam_plant"] = {}
            for _, f in self.families.iterrows():
                local = [p for p in f.plants if PLANT_REGION[p] == c["region"]]
                c["fam_plant"][f.family_code] = local[0] if local else f.plants[0]
        self.customers = custs

        # S4: three account managers leave; their accounts go vacant, then move to a successor
        rng_am = [a for a in self.ams if any(c["am"] == a["am_id"] for c in custs)]
        leavers = list(rng.choice(len(rng_am), len(S4_LEAVES), replace=False))
        self.owner_hist = []
        self.am_leave = {}
        for li, ai in enumerate(leavers):
            a = rng_am[ai]
            a["leave_date"] = iso(S4_LEAVES[li])
            succ = dict(am_id=self.ids.next("am", "AM{:04d}", 101), region=a["region"], team=a["team"],
                        hire_date=iso(add_months(S4_LEAVES[li], S4_VACANCY_MONTHS)), leave_date=None,
                        am_name=f"Account Manager {len(self.ams) + 1:03d}")
            self.ams.append(succ)
            self.am_leave[a["am_id"]] = (S4_LEAVES[li], succ["am_id"])

    # ---------------- simulation ----------------
    def simulate(self):
        for c in self.customers:
            self._simulate_customer(c)

    def _late_profile(self, plant: str, d: date):
        """Return (probability late, mean delay days) for a shipment from plant on date d."""
        p, mu = 0.07, 2.5
        if d >= LATE_DRIFT_FROM:
            p += 0.06 * min(1.0, (d - LATE_DRIFT_FROM).days / 240)
        if plant == S1_PLANT and S1_FROM <= d <= S1_TO:
            p, mu = 0.70, 11.0
        return p, mu

    def _simulate_customer(self, c):
        rng, cfg, T = self.rng, self.cfg, CUSTOMER_TYPES[c["type"]]
        M = len(self.months)
        churn_month, churn_kind, churn_story = None, None, None
        winback_month = None
        div_mult = np.ones(4)
        erosion = 1.0
        s5_eroding = (c["region"] == S5_REGION and c["type"] in S5_TYPES and rng.random() < S5_SHARE)
        stress_until = -1            # months with pre-churn stress signals
        project_on = rng.random() < 0.6
        cur_am = c["am"]
        hist_from = c["onboard"]
        exposure = {}                # story -> first exposure date
        s1_late = 0
        s3_hit = False

        def schedule(m_idx, kind, story, lead):
            nonlocal churn_month, churn_kind, churn_story, stress_until
            if churn_month is not None:
                return
            churn_month, churn_kind, churn_story = m_idx + lead, kind, story
            stress_until = churn_month

        for mi, m0 in enumerate(self.months):
            mdays = calendar.monthrange(m0.year, m0.month)[1]
            m_end = m0 + timedelta(days=mdays - 1)
            if m_end < c["onboard"]:
                continue

            # ---- account manager changes (S4) ----
            if cur_am in self.am_leave:
                leave_d, succ = self.am_leave[cur_am]
                if leave_d <= m_end:
                    self.owner_hist.append(dict(crm_account_id=c["crm_id"], am_id=cur_am, valid_from=iso(hist_from),
                                                valid_to=iso(leave_d)))
                    exposure.setdefault("S4", leave_d)
                    cur_am, hist_from = None, leave_d
                    c["_vacant_until"] = add_months(leave_d, S4_VACANCY_MONTHS)
                    c["_successor"] = succ
                    if c["tier"] in ("CORE", "TAIL") and rng.random() < 0.18:
                        schedule(mi, "full" if rng.random() < 0.6 else "partial", "S4", int(rng.integers(2, 5)))
            if cur_am is None and c.get("_vacant_until") and c["_vacant_until"] <= m_end:
                cur_am, hist_from = c["_successor"], c["_vacant_until"]

            # ---- S2 price increase reaction ----
            if (m0 == date(S2_DATE.year, S2_DATE.month, 1) and c["region"] in S2_REGIONS
                    and c["type"] in ("REG_MERCH", "NAT_DIST") and c["aff"][1] > 0.15):
                exposure["S2"] = S2_DATE
                r = rng.random()
                if r < 0.08:
                    schedule(mi, "full", "S2", int(rng.integers(1, 4)))
                elif r < 0.30:
                    div_mult[1] = 0.12           # moves insulation volume to a rival
                    c["_s2_divloss"] = True

            # ---- S5 competitor erosion ----
            if s5_eroding and m0 >= S5_DATE:
                exposure.setdefault("S5", S5_DATE)
                erosion *= S5_DECAY

            # ---- random churn with weak precursors ----
            if churn_month is None and rng.random() < T["hazard"]:
                schedule(mi, "full" if rng.random() < 0.7 else "partial", "RANDOM", int(rng.integers(2, 4)))

            # ---- churn state -> demand multiplier ----
            mult = 1.0
            if churn_month is not None and mi >= churn_month:
                k = mi - churn_month
                floor = 0.0 if churn_kind == "full" else 0.25
                mult = [0.45, 0.18][k] if k < 2 else floor
                if winback_month is None and churn_story == "RANDOM" and churn_kind == "full" and k == 0 and rng.random() < 0.10:
                    winback_month = churn_month + int(rng.integers(6, 13))
                if winback_month is not None and mi >= winback_month:
                    mult = 0.6
            stressed = churn_month is not None and mi >= churn_month - 3 and mi < churn_month
            if stressed and churn_story == "RANDOM":
                mult *= 0.85
            mult *= erosion

            # project-driven customers switch on and off
            if c["type"] in ("PREFAB_OEM", "LARGE_CONTR"):
                project_on = (rng.random() < 0.85) if project_on else (rng.random() < 0.5)
                mult *= 1.25 if project_on else 0.6

            season = SEASON.get(c["region"], SEASON["DEFAULT"])[m0.month - 1]
            market = self.market[(c["country"], m0)]
            lam = T["rate"] * (c["size"] ** 0.5) * season * market * mult * cfg.volume_scale
            if m0 < c["onboard"].replace(day=1):
                lam = 0
            elif (m0.year, m0.month) == (c["onboard"].year, c["onboard"].month):
                lam *= 0.5
            n_orders = int(rng.poisson(max(lam, 0)))

            # ---- orders ----
            late_this_month = 0
            for _ in range(n_orders):
                lo = max(1, c["onboard"].day if (m0.year, m0.month) == (c["onboard"].year, c["onboard"].month) else 1)
                od = m0 + timedelta(days=int(rng.integers(lo - 1, mdays)))
                if od > self.end:
                    continue
                res = self._make_order(c, od, div_mult, stressed)
                late_this_month += res["late"]
                if res["s1_late"]:
                    s1_late += res["s1_late"]
                    exposure.setdefault("S1", od)
                if res["s3_case"]:
                    s3_hit = True
                    exposure.setdefault("S3", od)

            # ---- story-driven churn checks at month end ----
            if S1_FROM <= m_end and m0 <= S1_TO and s1_late:
                p = T["sens"] * min(1.0, s1_late / 3)
                if rng.random() < p:
                    schedule(mi, "full" if rng.random() < 0.65 else "partial", "S1", int(rng.integers(1, 3)))
                s1_late = 0
            if s3_hit and not c.get("_s3_checked"):
                c["_s3_checked"] = True
                if rng.random() < 0.30:
                    schedule(mi, "full" if rng.random() < 0.6 else "partial", "S3", int(rng.integers(1, 3)))

            # ---- service tickets ----
            t_rate = 0.06 * (c["size"] ** 0.3) + 0.35 * late_this_month + (0.25 if stressed else 0)
            for _ in range(int(rng.poisson(t_rate * (1 if mult > 0.05 else 0.3)))):
                self._make_ticket(c, m0, mdays, late_this_month > 0, stressed)

            # ---- CRM interactions ----
            if cur_am is not None:
                rate = TIER_CONTACTS[c["tier"]] * (0.5 if stressed else 1.0) * (0.3 if mult < 0.05 else 1.0)
                for _ in range(int(rng.poisson(rate))):
                    self._make_interaction(c, cur_am, m0, mdays, late_this_month, stressed, mi)

            # ---- lost quotes (won quotes are created with their orders) ----
            conv = 0.55
            if c["region"] in S2_REGIONS and m0 >= S2_DATE and c["type"] in ("REG_MERCH", "NAT_DIST"):
                conv = 0.32
            if stressed or erosion < 0.8:
                conv *= 0.7
            exp_won = lam * T["quote"]
            n_lost = int(rng.poisson(exp_won * (1 - conv) / conv)) if exp_won > 0 else 0
            for _ in range(n_lost):
                qd = m0 + timedelta(days=int(rng.integers(0, mdays)))
                if qd <= self.end:
                    self._make_quote(c, qd, status="LOST" if qd < self.end - timedelta(days=30) else "OPEN")

        # close owner history
        self.owner_hist.append(dict(crm_account_id=c["crm_id"], am_id=cur_am or c.get("_successor"),
                                    valid_from=iso(hist_from), valid_to=None))
        c["churn_month"], c["churn_kind"], c["churn_story"] = churn_month, churn_kind, churn_story

        # ---- answer key ----
        base = dict(erp_customer_no=c["erp_no"], crm_account_id=c["crm_id"], customer_type=c["type"],
                    region=c["region"], country=c["country"], tier=c["tier"])
        if churn_month is not None and churn_month < M:
            self.truth.append(dict(base, story_id=churn_story, effect=f"{churn_kind}_churn",
                                   exposure_date=iso(exposure.get(churn_story)),
                                   churn_month=self.months[churn_month].strftime("%Y-%m"),
                                   winback_month=(self.months[winback_month].strftime("%Y-%m")
                                                  if winback_month is not None and winback_month < M else None)))
        for s, d in exposure.items():
            if s != churn_story:
                eff = "division_loss" if (s == "S2" and c.get("_s2_divloss")) else "erosion" if s == "S5" else "exposed_no_churn"
                self.truth.append(dict(base, story_id=s, effect=eff, exposure_date=iso(d), churn_month=None, winback_month=None))
        if c["country"] == S6_COUNTRY and c["onboard"] < S6_FROM:
            self.truth.append(dict(base, story_id="S6", effect="macro_dip_no_churn", exposure_date=iso(S6_FROM),
                                   churn_month=None, winback_month=None))

    def _make_order(self, c, od: date, div_mult, stressed):
        rng, T = self.rng, CUSTOMER_TYPES[c["type"]]
        order_no = self.ids.next("so", "{:010d}", 4500000001)
        target = float(rng.lognormal(np.log(T["basket"] * (c["size"] ** 0.5)) - 0.08, 0.4))
        n_lines = max(1, int(rng.poisson(T["lines"] - 1)) + 1)
        aff = c["aff"] * div_mult
        if stressed:  # buying fewer product lines before leaving
            top = int(np.argmax(aff))
            aff = np.where(np.arange(4) == top, aff, aff * 0.4)
        aff = aff / aff.sum()
        region = c["region"]
        tier_disc = {"STRATEGIC": 0.16, "KEY": 0.11, "CORE": 0.06, "TAIL": 0.02}[c["tier"]]
        mstart = od.replace(day=1)
        lines, by_plant, value = [], {}, 0.0
        weights = rng.dirichlet(np.ones(n_lines))
        for li in range(n_lines):
            d = DIV_CODES[int(rng.choice(4, p=aff))]
            fam = str(rng.choice(c["fams"][d]))
            mat = str(rng.choice(self.fam_materials[fam]))
            info = self.mat_info[mat]
            plant = c["fam_plant"][fam]
            price = info["list_price_eur_2021"] * self.price_idx[(d, region, mstart)]
            disc = max(0.0, min(0.35, tier_disc + rng.normal(0, 0.02)))
            unit_price = round(price, 2)
            qty = max(1.0, round(target * weights[li] / (unit_price * (1 - disc)), 0))
            net = round(qty * unit_price * (1 - disc), 2)
            value += net
            iso_year, iso_week, _ = od.isocalendar()
            batch = f"{plant[2:]}{str(iso_year)[2:]}{iso_week:02d}{info['category_code']}"
            ln = dict(order_no=order_no, line_no=(li + 1) * 10, material_no=mat, plant=plant, batch_no=batch,
                      quantity=qty, unit=info["base_unit"], unit_price_eur=unit_price, discount_pct=round(disc * 100, 1),
                      net_value_eur=net, _extract_ts=None)
            lines.append(ln)
            by_plant.setdefault(plant, []).append(ln)

        # quote that led to this order?
        quote_no = None
        if rng.random() < T["quote"]:
            qd = od - timedelta(days=int(rng.integers(3, 25)))
            quote_no = self._make_quote(c, max(qd, c["onboard"]), status="WON", order_no=order_no, value=value,
                                        division=lines[0]["material_no"])
        lead = int(rng.integers(3, 11))
        req = od + timedelta(days=lead)
        status = "OPEN"
        self.rows["erp_sales_orders"].append(dict(
            order_no=order_no, sold_to=c["erp_no"], order_date=iso(od), requested_delivery_date=iso(req),
            sales_org=SALES_ORG[c["country"]], distribution_channel=("10" if c["type"] in ("NAT_DIST", "REG_MERCH", "RETAIL") else "20"),
            currency="EUR", net_value=round(value, 2), source_quote_no=quote_no, order_status=status,
            created_ts=f"{iso(od)}T{int(rng.integers(6, 19)):02d}:{int(rng.integers(0, 60)):02d}:00"))
        self.rows["erp_sales_order_lines"].extend(lines)

        # deliveries: one per shipping plant
        late_count, s1_late, s3_case, last_actual = 0, 0, False, None
        order_rec = self.rows["erp_sales_orders"][-1]
        cancelled = rng.random() < 0.012
        if cancelled:
            order_rec["order_status"] = "CANCELLED"
            return dict(late=0, s1_late=0, s3_case=False)
        for plant, pl_lines in by_plant.items():
            p_late, mu = self._late_profile(plant, req)
            is_late = rng.random() < p_late
            delay = int(max(1, rng.gamma(2.0, mu / 2.0))) if is_late else int(rng.choice([0, 0, 0, -1]))
            actual = req + timedelta(days=delay)
            in_full = bool(rng.random() > (0.25 if is_late else 0.03))
            if actual > self.end:
                actual_s = None
            else:
                actual_s = iso(actual)
                last_actual = max(last_actual or actual, actual)
            self.rows["logistics_deliveries"].append(dict(
                delivery_no=self.ids.next("dl", "{:09d}", 800000001), order_no=order_no, ship_to=c["erp_no"],
                shipping_plant=plant, promised_date=iso(req), actual_delivery_date=actual_s,
                lines_ordered=len(pl_lines), lines_delivered=len(pl_lines) - (0 if in_full else int(rng.integers(1, len(pl_lines) + 1))),
                in_full_flag=("Y" if in_full else "N"), carrier=str(rng.choice(["TransEuro", "RoadLink", "NordFreight", "Own fleet"])),
                status=("DELIVERED" if actual_s else "IN_TRANSIT")))
            if is_late and actual_s:
                late_count += 1
                if plant == S1_PLANT and S1_FROM <= req <= S1_TO:
                    s1_late += 1
            # quality cases on delivered lines
            if actual_s:
                for ln in pl_lines:
                    info = self.mat_info[ln["material_no"]]
                    defective = (plant == S3_PLANT and info["category_code"] == S3_CAT and S3_FROM <= od <= S3_TO)
                    p_case = 0.35 if defective else 0.004 + (0.01 if is_late else 0)
                    if rng.random() < p_case:
                        self._make_quality_case(c, order_no, ln, actual, defective)
                        s3_case = s3_case or defective
        if last_actual is not None:
            order_rec["order_status"] = "DELIVERED" if all(
                d["actual_delivery_date"] for d in self.rows["logistics_deliveries"][-len(by_plant):]) else "PARTIAL"
            self._make_invoice(c, order_no, last_actual, round(value, 2), stressed)
        return dict(late=late_count, s1_late=s1_late, s3_case=s3_case)

    def _make_invoice(self, c, order_no, inv_date, amount, stressed):
        rng, T = self.rng, CUSTOMER_TYPES[c["type"]]
        inv_no = self.ids.next("inv", "{:010d}", 9000000001)
        due = inv_date + timedelta(days=T["terms"])
        self.rows["erp_invoices"].append(dict(invoice_no=inv_no, order_no=order_no, payer=c["erp_no"],
                                              invoice_date=iso(inv_date), due_date=iso(due), amount=amount, currency="EUR"))
        delay = rng.gamma(1.5, (T["paydelay"] + (12 if stressed else 0)) / 1.5) - 3
        paid = due + timedelta(days=int(round(delay)))
        if paid <= self.end:
            self.rows["erp_payments"].append(dict(payment_id=self.ids.next("pay", "PAY{:09d}"), invoice_no=inv_no,
                                                  payment_date=iso(paid), amount=amount, method="SEPA"))

    def _make_quote(self, c, qd, status, order_no=None, value=None, division=None):
        rng, T = self.rng, CUSTOMER_TYPES[c["type"]]
        qno = self.ids.next("q", "Q{:08d}", 30000001)
        div = self.mat_info[division]["division_code"] if division else DIV_CODES[int(rng.choice(4, p=c["aff"]))]
        if value is None:
            value = float(rng.lognormal(np.log(T["basket"] * c["size"] ** 0.5), 0.6))
        self.rows["crm_quotes"].append(dict(quote_no=qno, crm_account_id=c["crm_id"], quote_date=iso(qd),
                                            division_code=div, quote_value_eur=round(value * rng.uniform(0.95, 1.08), 2),
                                            status=status, won_order_no=order_no,
                                            valid_until=iso(qd + timedelta(days=30))))
        return qno

    def _make_quality_case(self, c, order_no, ln, deliv_date, defective):
        rng = self.rng
        opened = deliv_date + timedelta(days=int(rng.integers(2, 30)))
        if opened > self.end:
            return
        closed = opened + timedelta(days=int(rng.integers(5, 60)))
        ctype = str(rng.choice(["COMPLAINT", "RETURN", "CLAIM"], p=[0.5, 0.3, 0.2]))
        sev = "HIGH" if defective and rng.random() < 0.7 else str(rng.choice(["LOW", "MEDIUM", "HIGH"], p=[0.5, 0.4, 0.1]))
        defect = ("DELAMINATION" if defective else
                  str(rng.choice(["DAMAGED_IN_TRANSIT", "DIMENSION", "SURFACE", "WRONG_ITEM", "COLOUR"])))
        credit = round(ln["net_value_eur"] * (rng.uniform(0.3, 1.0) if ctype != "COMPLAINT" else rng.uniform(0, 0.2)), 2)
        self.rows["quality_cases"].append(dict(
            case_no=self.ids.next("qc", "QC{:07d}"), customer_no=c["erp_no"], order_no=order_no,
            material_no=ln["material_no"], batch_no=ln["batch_no"], plant=ln["plant"], opened_date=iso(opened),
            closed_date=iso(closed) if closed <= self.end else None, case_type=ctype, severity=sev,
            defect_code=defect, credit_note_eur=credit))

    def _make_ticket(self, c, m0, mdays, had_late, stressed):
        rng = self.rng
        d = m0 + timedelta(days=int(rng.integers(0, mdays)))
        if d > self.end:
            return
        cat = "DELIVERY_DELAY" if had_late and rng.random() < 0.6 else str(
            rng.choice(["ORDER_STATUS", "INVOICE_QUERY", "TECHNICAL_QUESTION", "DOCUMENTATION", "PRICING"]))
        opened = datetime(d.year, d.month, d.day, int(rng.integers(7, 18)), int(rng.integers(0, 60)))
        closed = opened + timedelta(hours=float(rng.gamma(2, 20)))
        csat = int(np.clip(round(rng.normal(3.0 if (had_late or stressed) else 4.1, 0.8)), 1, 5))
        self.rows["service_tickets"].append(dict(
            ticket_no=self.ids.next("tk", "INC{:07d}"), crm_account_id=c["crm_id"], opened_ts=opened.isoformat(),
            closed_ts=closed.isoformat() if closed.date() <= self.end else None, category=cat,
            priority=str(rng.choice(["P3", "P2", "P1"], p=[0.7, 0.25, 0.05])),
            channel=str(rng.choice(["PHONE", "EMAIL", "PORTAL"])), csat_score=csat))

    def _make_interaction(self, c, am, m0, mdays, late, stressed, mi):
        rng = self.rng
        d = m0 + timedelta(days=int(rng.integers(0, mdays)))
        if d > self.end:
            return
        itype = str(rng.choice(["CALL", "VISIT", "EMAIL", "MEETING"], p=[0.45, 0.2, 0.25, 0.1]))
        notes = ["Routine check-in, volumes in line with plan.", "Discussed upcoming project pipeline.",
                 "Shared new product documentation.", "Reviewed open orders and delivery schedule."]
        if late:
            notes += ["Customer raised recent delivery delays and asked for firm dates.",
                      "Escalation on late shipment; customer reports site downtime."]
        if stressed or (c["region"] in S2_REGIONS and m0 >= S2_DATE and c["type"] in ("REG_MERCH", "NAT_DIST")):
            notes += ["Customer mentioned a competitor offer at a lower price.",
                      "Buyer pushing back on the latest price list."]
        if c["region"] == S5_REGION and m0 >= S5_DATE:
            notes += ["New local supplier visiting the customer; ask for samples comparison."]
        if stressed:
            notes += ["Buyer was hard to reach; meeting postponed.", "Customer reviewing supplier panel for next year."]
        dispute = bool(stressed and rng.random() < 0.08)
        self.rows["crm_interactions"].append(dict(
            interaction_id=self.ids.next("ia", "IA{:08d}"), crm_account_id=c["crm_id"], am_id=am,
            interaction_date=iso(d), interaction_type=itype, subject=f"{itype.title()} with {c['name'].split(' ')[0]}",
            note_text=str(rng.choice(notes)), contract_dispute_flag=("Y" if dispute else "N")))

    # ---------------- master data snapshots ----------------
    def master_tables(self):
        type_label = {k: v["label"] for k, v in CUSTOMER_TYPES.items()}
        erp_c = [dict(customer_no=c["erp_no"], name=c["name"], country=c["country"], sales_org=SALES_ORG[c["country"]],
                      customer_group=c["type"], parent_group_no=c["parent"],
                      payment_terms=f"NT{CUSTOMER_TYPES[c['type']]['terms']}", rebate_agreement=("X" if c["rebate"] else ""),
                      created_on=iso(c["onboard"]), blocked_flag="") for c in self.customers]
        crm_a = [dict(crm_account_id=c["crm_id"], account_name=c["name"].upper() if self.rng.random() < 0.1 else c["name"],
                      erp_customer_no=c["erp_no"], customer_type=type_label[c["type"]], tier=c["tier"],
                      region=c["region"], country=c["country"], owner_am_id=c["am"], created_date=iso(c["onboard"]),
                      rebate_agreement=c["rebate"]) for c in self.customers]
        users = [dict(am_id=a["am_id"], am_name=a["am_name"], region=a["region"], team=a["team"],
                      hire_date=a["hire_date"], leave_date=a["leave_date"]) for a in self.ams]
        return pd.DataFrame(erp_c), pd.DataFrame(crm_a), pd.DataFrame(users), pd.DataFrame(self.owner_hist)

    # ---------------- defects ----------------
    def inject_defects(self, t: dict[str, pd.DataFrame]):
        rng = self.rng

        def pick(df, share):
            return df.sample(frac=share, random_state=int(rng.integers(1e9))).index

        # duplicates re-sent in a later extract
        for name in ["erp_sales_orders", "logistics_deliveries"]:
            df = t[name]
            dup = df.loc[pick(df, 0.01)].copy()
            dup["_resent"] = True
            t[name] = pd.concat([df, dup], ignore_index=True)
        # German-format dates from one ERP interface
        df = t["erp_sales_orders"]
        idx = pick(df, 0.02)
        df.loc[idx, "order_date"] = pd.to_datetime(df.loc[idx, "order_date"]).dt.strftime("%d.%m.%Y")
        df = t["service_tickets"]
        idx = pick(df, 0.02)
        df.loc[idx, "opened_ts"] = pd.to_datetime(df.loc[idx, "opened_ts"]).dt.strftime("%m/%d/%Y %H:%M")
        # CRM type spelling variants, missing ERP cross-reference
        df = t["crm_accounts"]
        idx = pick(df, 0.05)
        df.loc[idx, "customer_type"] = [str(rng.choice(TYPE_VARIANTS[v])) for v in df.loc[idx, "customer_type"]]
        df.loc[pick(df, 0.02), "erp_customer_no"] = None
        # orphan deliveries
        df = t["logistics_deliveries"]
        idx = pick(df, 0.005)
        df.loc[idx, "order_no"] = [f"{int(x) + 90000000:010d}" for x in df.loc[idx, "order_no"]]
        df.loc[pick(df, 0.03), "carrier"] = None
        # comma decimals in invoices
        df = t["erp_invoices"]
        df["amount"] = df["amount"].astype(object)
        idx = pick(df, 0.005)
        df.loc[idx, "amount"] = [f"{v:.2f}".replace(".", ",") for v in df.loc[idx, "amount"]]
        # missing values
        df = t["service_tickets"]
        df["csat_score"] = df["csat_score"].astype("Int64")
        df.loc[pick(df, 0.60), "csat_score"] = pd.NA
        df = t["quality_cases"]
        df.loc[pick(df, 0.08), "severity"] = None
        df = t["crm_interactions"]
        df.loc[pick(df, 0.12), "note_text"] = None
        # trailing spaces on material numbers
        df = t["erp_sales_order_lines"]
        idx = pick(df, 0.01)
        df.loc[idx, "material_no"] = df.loc[idx, "material_no"] + "  "
        return t

    # ---------------- write ----------------
    def write(self):
        cfg, out = self.cfg, self.cfg.out
        erp_c, crm_a, users, owner = self.master_tables()
        tables = {k: pd.DataFrame(v) for k, v in self.rows.items()}
        tables.update({"erp_customers": erp_c, "crm_accounts": crm_a, "crm_users": users,
                       "crm_account_owner_history": owner, "erp_products": self.products,
                       "erp_plants": self.plants, "erp_price_events": self.price_events,
                       "ext_market_index": self.market_index})
        if cfg.defects:
            tables = self.inject_defects(tables)

        # how each table is split into files (monthly extracts for transactions)
        date_col = {"erp_sales_orders": "created_ts", "erp_sales_order_lines": None, "erp_invoices": "invoice_date",
                    "erp_payments": "payment_date", "crm_interactions": "interaction_date", "crm_quotes": "quote_date",
                    "logistics_deliveries": "promised_date", "quality_cases": "opened_date",
                    "service_tickets": None}
        # order lines follow their order's extract month
        so = tables["erp_sales_orders"].drop_duplicates("order_no")
        so_month = dict(zip(so["order_no"], so["created_ts"].str[:7]))
        files, counts = [], {}
        for name, df in tables.items():
            system, tname = name.split("_", 1)
            folder = os.path.join(out, "bronze", system, tname)
            os.makedirs(folder, exist_ok=True)
            df = df.copy()
            df["_source_system"] = {"erp": "SAP_ECC_NV", "crm": "CRM_CLOUD", "logistics": "TMS",
                                    "quality": "QMS", "service": "SERVICEDESK", "ext": "EXT_STATS"}[system]
            counts[name] = int(len(df))
            if name in date_col:
                if name == "erp_sales_order_lines":
                    month = df["order_no"].map(so_month)
                elif name == "service_tickets":
                    month = to_dt(df["opened_ts"]).dt.strftime("%Y-%m")
                else:
                    month = df[date_col[name]].astype(str).str[:7]
                    month = month.where(month.str.match(r"^\d{4}-\d{2}$"), None)
                    if name == "erp_sales_orders":
                        alt = to_dt(df["order_date"])
                        month = month.fillna(alt.dt.strftime("%Y-%m"))
                month = month.fillna(self.end.strftime("%Y-%m"))
                if "_resent" in df:  # re-sent duplicates land in the next month's extract
                    rs = df["_resent"].fillna(False).astype(bool)
                    month = month.where(~rs, (pd.PeriodIndex(month.tolist(), freq="M") + 1).astype(str).tolist())
                    df = df.drop(columns="_resent")
                df = df.drop(columns=[c for c in ["_extract_ts"] if c in df])
                for mth, part in df.groupby(month):
                    y, mo = map(int, mth.split("-"))
                    ext = date(y, mo, calendar.monthrange(y, mo)[1]) + timedelta(days=1)
                    part = part.assign(_extract_ts=f"{ext.isoformat()}T02:00:00Z")
                    fn = os.path.join(folder, f"{tname}_{mth.replace('-', '')}.csv")
                    part.to_csv(fn, index=False)
                    files.append(os.path.relpath(fn, out))
            else:
                df["_extract_ts"] = f"{(self.end + timedelta(days=1)).isoformat()}T02:00:00Z"
                fn = os.path.join(folder, f"{tname}_full.csv")
                df.to_csv(fn, index=False)
                files.append(os.path.relpath(fn, out))

        # answer key (outside bronze)
        os.makedirs(os.path.join(out, "_answer_key"), exist_ok=True)
        truth = pd.DataFrame(self.truth)
        truth.to_csv(os.path.join(out, "_answer_key", "churn_truth.csv"), index=False)

        checks = self.self_checks(truth)
        manifest = dict(generator="northvale_bronze_generator", version=GEN_VERSION, config=asdict(cfg),
                        config_hash=hashlib.sha256(json.dumps(asdict(cfg), sort_keys=True).encode()).hexdigest()[:16],
                        generated_at=datetime.now(timezone.utc).isoformat(), row_counts=counts,
                        file_count=len(files), files=sorted(files), self_checks=checks)
        with open(os.path.join(out, "_manifest.json"), "w") as f:
            json.dump(manifest, f, indent=2, default=str)
        return counts, checks

    def self_checks(self, truth: pd.DataFrame) -> dict:
        """Quick sanity checks on the clean simulation (before defects)."""
        so = pd.DataFrame(self.rows["erp_sales_orders"])
        so = so[so.order_status != "CANCELLED"].copy()
        so["d"] = pd.to_datetime(so["order_date"])
        # 90-day value-drop label at quarterly as-of dates, eligible customers only
        rates = []
        last = pd.Timestamp(self.end)
        qstarts = pd.date_range(pd.Timestamp(self.start) + pd.DateOffset(months=12), last - pd.Timedelta(days=90), freq="MS")
        for asof in [d - pd.Timedelta(days=1) for d in qstarts if d.month in (1, 4, 7, 10)]:
            past = so[(so.d > asof - pd.Timedelta(days=365)) & (so.d <= asof)]
            fut = so[(so.d > asof) & (so.d <= asof + pd.Timedelta(days=90))]
            g = past.groupby("sold_to").agg(v=("net_value", "sum"), n=("order_no", "nunique"))
            g = g[g.n >= 3]
            fv = fut.groupby("sold_to")["net_value"].sum().reindex(g.index).fillna(0)
            lab = fv < 0.5 * g.v / (365 / 90)
            rates.append(dict(as_of=asof.date().isoformat(), eligible=int(len(g)), label_rate=round(float(lab.mean()), 3)))
        dl = pd.DataFrame(self.rows["logistics_deliveries"])
        dl = dl[dl.actual_delivery_date.notna()]
        late = pd.to_datetime(dl.actual_delivery_date) > pd.to_datetime(dl.promised_date)
        s1 = dl.shipping_plant.eq(S1_PLANT) & pd.to_datetime(dl.promised_date).between(pd.Timestamp(S1_FROM), pd.Timestamp(S1_TO))
        story_counts = truth.groupby(["story_id", "effect"]).size().reset_index(name="n").to_dict("records") if len(truth) else []
        return dict(
            customers=len(self.customers),
            revenue_eur_by_year={str(k): round(float(v) / 1e6, 1) for k, v in so.groupby(so.d.dt.year)["net_value"].sum().items()},
            label_rate_by_quarter=rates,
            mean_label_rate=round(float(np.mean([r["label_rate"] for r in rates])), 3) if rates else None,
            late_rate_overall=round(float(late.mean()), 3),
            late_rate_s1_window_plant=round(float(late[s1].mean()), 3) if s1.any() else None,
            story_counts=story_counts,
        )


# COMMAND ----------

# MAGIC %md
# MAGIC ## Generate and copy to the volumes

# COMMAND ----------

import os, shutil, tempfile, time

for vol in (RAW_VOL, KEY_VOL):
    spark.sql(f"CREATE VOLUME IF NOT EXISTS `{CATALOG}`.`{SCHEMA}`.`{vol}`")

if dbutils.widgets.get("overwrite") == "true":
    for p in (RAW_ROOT, KEY_ROOT):
        if os.path.exists(p):
            shutil.rmtree(p)
elif os.path.exists(RAW_ROOT + "/bronze"):
    raise RuntimeError(f"{RAW_ROOT} already has data. Set overwrite to true or pick another volume.")

local_out = tempfile.mkdtemp(prefix="northvale_")
cfg = Config(seed=int(dbutils.widgets.get("seed")), start=dbutils.widgets.get("start"),
             end=dbutils.widgets.get("end"), n_customers=int(dbutils.widgets.get("customers")),
             volume_scale=float(dbutils.widgets.get("volume_scale")),
             defects=dbutils.widgets.get("inject_defects") == "true", out=local_out)
t0 = time.time()
gen = Generator(cfg)
gen.build_reference(); print("reference data ready")
gen.build_customers(); print(f"{cfg.n_customers} customers ready")
gen.simulate();        print(f"simulated {len(gen.months)} months in {time.time() - t0:.0f}s")
counts, checks = gen.write(); print(f"files written locally in {time.time() - t0:.0f}s")

# bronze + manifest -> raw volume; answer key -> separate volume
shutil.copytree(os.path.join(local_out, "bronze"), RAW_ROOT + "/bronze", dirs_exist_ok=True)
shutil.copy(os.path.join(local_out, "_manifest.json"), RAW_ROOT + "/_manifest.json")
shutil.copytree(os.path.join(local_out, "_answer_key"), KEY_ROOT, dirs_exist_ok=True)
shutil.rmtree(local_out)
print(f"copied to volumes in {time.time() - t0:.0f}s")

# COMMAND ----------

import pandas as pd
display(pd.DataFrame(sorted(counts.items()), columns=["table", "rows"]))
print("Label rate (90-day value drop, eligible customers):", checks["mean_label_rate"])
print("Late-delivery rate overall:", checks["late_rate_overall"], "| plant P-NL01 during outage:", checks["late_rate_s1_window_plant"])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Read back with PySpark and check
# MAGIC Every folder is read as CSV with a header. Counts should match the table above.

# COMMAND ----------

from pyspark.sql import functions as F

def bronze(system, table):
    return (spark.read.option("header", "true").option("escape", '"')
            .csv(f"{RAW_ROOT}/bronze/{system}/{table}/"))

rows = []
for system in sorted(os.listdir(RAW_ROOT + "/bronze")):
    for table in sorted(os.listdir(f"{RAW_ROOT}/bronze/{system}")):
        df = bronze(system, table)
        rows.append((system, table, df.count(), len(df.columns),
                     len(os.listdir(f"{RAW_ROOT}/bronze/{system}/{table}"))))
display(spark.createDataFrame(rows, "system string, table string, rows long, columns int, files int"))

# COMMAND ----------

# Referential checks. Small unresolved shares are the injected defects (orphans, trailing spaces).
orders, lines = bronze("erp", "sales_orders"), bronze("erp", "sales_order_lines")
checks_fk = [
    ("order_lines.order_no -> sales_orders", lines, "order_no", orders, "order_no"),
    ("order_lines.material_no -> products", lines, "material_no", bronze("erp", "products"), "material_no"),
    ("deliveries.order_no -> sales_orders", bronze("logistics", "deliveries"), "order_no", orders, "order_no"),
    ("invoices.order_no -> sales_orders", bronze("erp", "invoices"), "order_no", orders, "order_no"),
    ("payments.invoice_no -> invoices", bronze("erp", "payments"), "invoice_no", bronze("erp", "invoices"), "invoice_no"),
    ("sales_orders.sold_to -> erp customers", orders, "sold_to", bronze("erp", "customers"), "customer_no"),
    ("quality cases.order_no -> sales_orders", bronze("quality", "cases"), "order_no", orders, "order_no"),
    ("tickets.crm_account_id -> crm accounts", bronze("service", "tickets"), "crm_account_id", bronze("crm", "accounts"), "crm_account_id"),
    ("crm accounts.erp_customer_no -> erp customers", bronze("crm", "accounts"), "erp_customer_no", bronze("erp", "customers"), "customer_no"),
    ("interactions.am_id -> crm users", bronze("crm", "interactions"), "am_id", bronze("crm", "users"), "am_id"),
]
res = []
for name, child, ck, parent, pk in checks_fk:
    c = child.where(F.col(ck).isNotNull()).select(F.col(ck).alias("k"))
    total = c.count()
    bad = c.join(parent.select(F.col(pk).alias("k")).distinct(), "k", "left_anti").count()
    res.append((name, total, bad, round(100.0 * bad / max(total, 1), 3)))
display(spark.createDataFrame(res, "check string, child_rows long, unresolved long, unresolved_pct double"))

# COMMAND ----------

# Story check S1: late deliveries by month for the plant with the outage vs all others
d = (bronze("logistics", "deliveries").where(F.col("actual_delivery_date").isNotNull())
     .withColumn("month", F.substring("promised_date", 1, 7))
     .withColumn("late", (F.to_date("actual_delivery_date") > F.to_date("promised_date")).cast("int"))
     .withColumn("plant_group", F.when(F.col("shipping_plant") == "P-NL01", "P-NL01").otherwise("other plants")))
display(d.where("month >= '2024-07' AND month <= '2025-12'")
         .groupBy("month", "plant_group").agg(F.round(F.avg("late"), 3).alias("late_rate")).orderBy("month"))

# COMMAND ----------

# Story check S3: quality cases by defect code and month (DELAMINATION spike = defective batch)
display(bronze("quality", "cases").withColumn("month", F.substring("opened_date", 1, 7))
        .where("month >= '2025-03' AND month <= '2025-11'")
        .groupBy("month", "defect_code").count().orderBy("month"))

# COMMAND ----------

# Ground truth summary (evaluation only). Read from the separate answer-key volume.
truth = spark.read.option("header", "true").csv(KEY_ROOT + "/churn_truth.csv")
display(truth.groupBy("story_id", "effect").count().orderBy("story_id", "effect"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Next step
# MAGIC Bronze ingest reads `/Volumes/<catalog>/<schema>/<raw volume>/northvale/bronze/<system>/<table>/` incrementally and adds `_ingested_at` and `_source_file`. The answer-key volume should not be granted to the pipeline's service principal.
