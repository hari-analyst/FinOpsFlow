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

## Marts (added in the aggregation step)

| Model | Built from | Rows | Grain | Purpose |
|---|---|---|---|---|
| daily_cost | stg_focus_costs | about 1,890 | day x provider x account x service category | Required Week 2 aggregation by Day, Account and ServiceCategory |
| daily_unit_cost | daily_cost, stg_dau | 90 | one row per day | Unit economics: cost per active user, per premium user and per 1,000 API calls |

Marts are materialized as tables, because dashboards read them often and they are small.

## Tests (about 20, all passing)

| Type | Where | What it checks |
|---|---|---|
| not_null | staging and marts schema.yml | Key columns have no empty values |
| unique | dau usage_date, daily_cost_key, daily_unit_cost charge_date | No duplicate rows |
| accepted_values | provider_name, service_category | Only known provider and category names |
| singular: assert_daily_cost_matches_staging | tests/ | Mart total equals staging total |
| singular: assert_no_negative_costs | tests/ | No negative money |
| singular: assert_cost_not_above_list_price | tests/ | Effective and billed cost never exceed list price |

Run all tests with: cd finopsflow_dbt and then dbt test

## Unit economics models (Week 3)

| Model | Grain | Purpose |
|---|---|---|
| daily_user_allocation | day x user tier (180 rows) | Allocates shared compute and database cost across premium and free users using premium_weight |
| team_service_cost | month x team x provider x category (72 rows) | Prepares the Sankey diagram |

Setting: premium_weight in dbt_project.yml vars. Extra tests: allocation equals real cost, premium costs more than free.
Method details: docs/unit_economics.md
