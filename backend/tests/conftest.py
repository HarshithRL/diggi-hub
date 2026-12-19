"""Make the backend modules and the Databricks package importable from the test runner."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for path in (
    ROOT,
    ROOT / "backend",
    ROOT / "packages" / "platform-databricks" / "src",
    ROOT / "packages" / "platform-database" / "src",
    ROOT / "packages" / "platform-models" / "src",
    ROOT / "packages" / "authorization" / "src",
):
    sys.path.insert(0, str(path))
