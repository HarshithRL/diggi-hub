"""Probe SharePoint version history for gov-sharepoint-volume and print replace timing."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "packages" / "platform-graph-api" / "src"
sys.path.insert(0, str(SRC))

import importlib  # noqa: E402

from platform_graph_api.auth import GraphTokenProvider  # noqa: E402

spmod = importlib.import_module("platform_graph_api.sharepoint")

CONFIG = (
    Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "platform-graph-api.yml"
)
SCOPE = os.getenv("PLATFORM_GRAPH_API_SECRET_SCOPE", "WE-SPOKE-MDP-AUT-T-KV")
PROFILE = os.getenv("DATABRICKS_CONFIG_PROFILE", "dev")
BRUSSELS = ZoneInfo("Europe/Brussels")


def _secret(key: str) -> str:
    # Credential bootstrap only; analysis is SharePoint version timestamps.
    proc = subprocess.run(
        [
            "databricks",
            "secrets",
            "get-secret",
            SCOPE,
            key,
            "--profile",
            PROFILE,
            "--output",
            "json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip().splitlines()[:1]
        raise SystemExit(f"secret fetch failed for {key}: {err[0] if err else 'unknown'}")
    raw = json.loads(proc.stdout).get("value", "")
    return base64.b64decode(raw).decode("utf-8")


def _provider() -> GraphTokenProvider:
    if os.getenv("GRAPH_CLIENT_ID") and os.getenv("GRAPH_CLIENT_SECRET"):
        cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
        tenant = os.getenv("GRAPH_TENANT_ID") or cfg["graph_api"]["m2m"]["tenant_id"]
        return GraphTokenProvider.from_m2m(
            tenant_id=tenant,
            client_id=os.environ["GRAPH_CLIENT_ID"],
            client_secret=os.environ["GRAPH_CLIENT_SECRET"],
        )
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    m2m = cfg["graph_api"]["m2m"]
    return GraphTokenProvider.from_m2m(
        tenant_id=m2m["tenant_id"],
        client_id=_secret(m2m["kv_secret_client_id"]),
        client_secret=_secret(m2m["kv_secret_client_secret"]),
    )


def main() -> None:
    os.environ.setdefault("PLATFORM_GRAPH_API_CONFIG", str(CONFIG))
    auth = _provider()
    client = spmod.sharepoint(auth=auth, task="gov-sharepoint-volume")
    print("AUTH", repr(auth))
    print("LOCATION", client.location)

    rows = client.list_all_versions()
    print(f"FILES {len(rows)}")

    hour_counter: Counter[str] = Counter()
    weekday_counter: Counter[str] = Counter()
    minute_counter: Counter[str] = Counter()
    by_file: dict[str, list[datetime]] = {}
    who_counter: Counter[str] = Counter()

    for row in rows:
        print(f"\n=== {row['name']} ({len(row['versions'])} versions) ===")
        for v in row["versions"]:
            raw = v.get("lastModified")
            if not raw:
                print(f"  v{v['id']}  <no timestamp>  by {v.get('modifiedBy')}")
                continue
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(BRUSSELS)
            hour_counter[dt.strftime("%H")] += 1
            weekday_counter[dt.strftime("%a")] += 1
            minute_counter[f"{dt.hour:02d}:{dt.minute:02d}"] += 1
            who = v.get("modifiedBy") or "?"
            who_counter[who] += 1
            by_file.setdefault(row["name"], []).append(dt)
            mark = "*" if v.get("isCurrent") else " "
            print(
                f"  {mark} v{v['id']:<6} {dt.isoformat(timespec='seconds')}  "
                f"by {who}  size={v.get('size')}"
            )

    print("\n=== PATTERN: hour-of-day Europe/Brussels ===")
    for hour, count in sorted(hour_counter.items()):
        print(f"  {hour}:00  {count} version(s)  {'#' * min(count, 40)}")

    print("\n=== PATTERN: weekday Europe/Brussels ===")
    for day in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]:
        if day in weekday_counter:
            print(f"  {day}  {weekday_counter[day]}")

    print("\n=== Top clock times Europe/Brussels ===")
    for stamp, count in minute_counter.most_common(20):
        print(f"  {stamp}  {count}")

    print("\n=== Modified-by ===")
    for who, count in who_counter.most_common():
        print(f"  {who}  {count}")

    print("\n=== Inter-version gaps ===")
    for name, times in by_file.items():
        times = sorted(times)
        if len(times) < 2:
            print(f"  {name}: only {len(times)} timestamp(s)")
            continue
        gaps_h = [(b - a).total_seconds() / 3600.0 for a, b in zip(times, times[1:])]
        avg = sum(gaps_h) / len(gaps_h)
        print(
            f"  {name}: {len(times)} versions, avg gap={avg:.1f}h, "
            f"min={min(gaps_h):.1f}h, max={max(gaps_h):.1f}h"
        )


if __name__ == "__main__":
    main()
