import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (
    ROOT / "packages" / "platform-models" / "src",
    ROOT / "packages" / "platform-database" / "src",
    ROOT / "packages" / "platform-databricks" / "src",
    ROOT,
):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

# psycopg's async driver needs a selector loop on Windows (the app does the same in __main__).
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
