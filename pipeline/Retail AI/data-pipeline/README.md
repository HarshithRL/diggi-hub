# Northvale data pipeline (Lakeflow SDP)

Workspace path: `/Workspace/Users/harshith.r@diggibyte.com/Retail AI/data-pipeline`

## Flow

```
landing volume CSV
  → bronze.*          (Auto Loader streaming tables, all strings + lineage)
  → bronze.dq_*       (manifest + data quality MVs)
  → silver.*          (typed, deduped dims/facts + quarantine)
```

Landing root: `/Volumes/harshith_r/bronze/landing/northvale/bronze/{source}/{entity}/`

## DQ tables

| Table | Grain |
|---|---|
| `harshith_r.bronze.dq_file_manifest` | source × entity × file |
| `harshith_r.bronze.dq_source_summary` | source × entity vs `_manifest.json` |
| `harshith_r.bronze.dq_file_quality` | per-file rescued / null-key / empty |
| `harshith_r.bronze.dq_column_profile` | source × entity × column null rates |
| `harshith_r.bronze.dq_key_duplicates` | business-key duplicate counts |

## Test locally first

```bash
cd data-pipeline
pip install -r requirements-dev.txt
pytest
```

## Deploy (CLI profile `diggi_hak`)

Upload only pipeline source (not local event dumps):

```bash
databricks workspace mkdirs "/Workspace/Users/harshith.r@diggibyte.com/Retail AI/data-pipeline" --profile diggi_hak
databricks workspace import-dir ./data-pipeline "/Workspace/Users/harshith.r@diggibyte.com/Retail AI/data-pipeline" --overwrite --profile diggi_hak
```

Pipeline id: `9618eaa8-9519-49b6-9d2b-fb1b46b74438` (`northvale_bronze_silver_dq`).
Libraries are limited to `northvale_catalog.py`, `bronze/**`, `dq/**`, `silver/**` (tests stay out of the SDP graph).
