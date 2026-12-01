"""Aladdin home dashboard mock payload."""

from __future__ import annotations


def _format_money(n: float | int) -> str:
    if not n:
        return "€0"
    if n >= 1_000_000:
        return f"€{(n / 1_000_000):.1f}m"
    if n >= 1_000:
        return f"€{round(n / 1000)}k"
    return f"€{n}"


def dashboard_payload():
    """Seeded home payload matching the reference Aladdin dashboard."""
    return {
        "counts": {"active": 2, "onHold": 0, "completed": 0},
        "kpis": [
            {"label": "Total projects", "value": "2"},
            {"label": "Active projects", "value": "2"},
            {"label": "On hold", "value": "0"},
            {"label": "Completed", "value": "0"},
        ],
        "rows": [
            {
                "id": "prj-test-1",
                "name": "Test 1",
                "projectId": "PRJ-2026-0001",
                "owner": "You",
                "updatedLabel": "Oct 22",
                "stage": {
                    "key": "files",
                    "label": "Files",
                    "hint": "none yet",
                    "hintTone": "muted",
                    "pips": ["current", "todo", "todo", "todo"],
                },
            },
            {
                "id": "prj-france-fasteners",
                "name": "France — screw & fastener selection",
                "projectId": "PRJ-2026-0002",
                "owner": "Aladdin team",
                "updatedLabel": "Oct 12",
                "stage": {
                    "key": "comparison",
                    "label": "Comparison",
                    "hint": "",
                    "hintTone": "",
                    "pips": ["done", "done", "done", "done"],
                },
            },
        ],
        "stageBars": [
            {"key": "files", "label": "Files", "count": 1},
            {"key": "knowledge", "label": "Knowledge", "count": 0},
            {"key": "gaps", "label": "Gaps", "count": 0},
            {"key": "comparison", "label": "Comparison", "count": 1},
        ],
        "attention": [
            {
                "id": "prj-test-1-files",
                "kind": "files",
                "title": "Test 1 has no files yet",
                "subtitle": "Created by you · Oct 22",
                "action": "Add files",
                "to": "/aladdin/chat",
            },
        ],
        "spendTotal": _format_money(1_840_000),
        "spendLine": "All in Fasteners / mechanical fixings",
        "spendByCategory": [
            {
                "category": "Fasteners / mechanical fixings",
                "amount": _format_money(1_840_000),
                "barWidth": 100,
            },
        ],
        "topVendors": [
            {"name": "Würth", "amount": _format_money(612_000), "barWidth": 96},
            {"name": "Bossard", "amount": _format_money(640_000), "barWidth": 100},
            {"name": "Fabory", "amount": _format_money(498_000), "barWidth": 78},
        ],
    }
