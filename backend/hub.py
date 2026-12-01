"""Mock data for the Hub page (demo / no DB).

Greeting uses the signed-in Databricks display name. Module cards / filters feed GET /api/modules.
"""


# ---------------------------------------------------------------------------
# Hero  (hub-hero h1)
# ---------------------------------------------------------------------------

def hub_greeting(display_name=""):
    """Format the hub hero title as \"Hey {first name}\"."""
    name = (display_name or "").strip()
    first = name.split()[0] if name else ""
    return f"Hey {first}" if first else "Hey"


# ---------------------------------------------------------------------------
# Modules  (hub-layout tiles + filter tabs)
# Card copy matches the hub UI: title, tagline, capability pills, Beta badge.
# category values drive the filter tabs (All + each unique category).
# ---------------------------------------------------------------------------

MODULES = [
    {
        "id": "aladdin",
        "name": "Aladdin",
        "tagline": "Shortlists vendors, compares quotes, and tracks open purchase orders.",
        "category": "Aladdin",
        "hue": 168,
        "glyph": "doc",
        "status": "live",
        "model": "Reasoning · Large",
        "latency_ms": 880,
        "accuracy": 93.4,
        "sessions_this_week": 186,
        "capabilities": [
            "Vendor Comparison",
            "RFQ Generation",
            "Purchase orders",
            "Contract Management",
        ],
        "data_sources": ["Vendor master", "Quote inbox", "Open PO register"],
        "starters": [
            "Compare the three quotes on PO-4418",
            "Which open purchase orders are past their promised date?",
            "Draft an RFQ for insulation suppliers",
        ],
    },
    {
        "id": "aladdin-v2",
        "name": "Aladdin V2",
        "tagline": "Plant cost blocks, loss cockpit, and scrap for Delfzijl and KOB.",
        "category": "Aladdin V2",
        "hue": 38,
        "glyph": "coin",
        "status": "beta",
        "model": "Reasoning · Large",
        "latency_ms": 720,
        "accuracy": 91.2,
        "sessions_this_week": 24,
        "capabilities": [
            "Cost blocks",
            "Loss cockpit",
            "Scrap Pareto",
        ],
        "data_sources": ["synapse-prd.pbi", "Plant workbook"],
        "starters": [
            "Where is conversion cost sitting this year at Delfzijl?",
            "Which scrap reasons drive the most euro waste?",
            "How do the cost blocks reconcile to the P&L?",
        ],
    },
]

# Filter tab order after "All" (role="tab" buttons).
_CATEGORY_ORDER = ("Aladdin", "Aladdin V2")


def hub_categories(modules=None):
    """Ordered category labels for the hub filter tabs."""
    catalog = modules if modules is not None else MODULES
    ordered = [c for c in _CATEGORY_ORDER if any(m["category"] == c for m in catalog)]
    ordered += sorted({m["category"] for m in catalog} - set(ordered))
    return ordered


def modules_catalog():
    """Full module catalog for the hub (before grant / filter)."""
    return list(MODULES)
