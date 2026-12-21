# dbt Project Notes

Project: finopsflow_dbt (dbt Core with the dbt-duckdb adapter)
Database: data/finopsflow.duckdb
Run dbt from inside the finopsflow_dbt folder.

## Layers

| Layer | Folder | Materialization | Purpose |
|---|---|---|---|
| Sources | (declared in models/staging/sources.yml) | existing tables | Raw tables loaded by focus_engine/load_duckdb.py |
| Staging | models/staging | view | Light cleaning: snake_case names, correct types, no business logic |
| Marts | models/marts | table | Aggregated results for dashboards (added in the next step) |

## Sources
- finopsflow.focus_costs: AWS and Azure FOCUS rows, about 9.9 million
- finopsflow.dau: 90 daily rows of users and API calls

## Staging models
| Model | Built from | Rows | Notes |
|---|---|---|---|
| stg_focus_costs | source focus_costs | about 9.9 million | 19 columns; adds charge_date; ServiceCategory, costs and team renamed |
| stg_dau | source dau | 90 | date renamed to usage_date |

## Why views for staging
A view stores no data, so it builds instantly and uses no extra disk space.
Copying 9.9 million rows into a second table would add no value at this stage.

## Verification
focus_engine/verify_dbt.py checks the objects exist, row counts, column count,
and that effective cost in staging equals effective cost in the raw table.

## Commands
- dbt debug : check the configuration and database connection
- dbt run   : build all models
- dbt ls    : list models and sources
