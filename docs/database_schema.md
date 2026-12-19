# Database Schema

Database file: data/finopsflow.duckdb (DuckDB, an OLAP database stored in a single file)
Created by:    focus_engine/load_duckdb.py
Checked by:    focus_engine/verify_duckdb.py

## Tables

### focus_costs  (about 9.9 million rows)
AWS and Azure billing rows in the FOCUS 1.0 core format, stacked with UNION ALL BY NAME.
Sorted by ChargePeriodStart so that date-range queries can skip blocks of rows.

| Column | Type | Meaning |
|---|---|---|
| ProviderName | VARCHAR | AWS or Azure |
| BillingAccountId | VARCHAR | Who pays the bill |
| SubAccountId | VARCHAR | AWS account or Azure subscription |
| BillingCurrency | VARCHAR | Currency of the costs (USD) |
| BillingPeriodStart / End | TIMESTAMP | Billing month |
| ChargePeriodStart / End | TIMESTAMP | When the usage happened |
| ChargeCategory | VARCHAR | Usage |
| PricingCategory | VARCHAR | Standard or Committed |
| ServiceName | VARCHAR | Provider service name |
| ServiceCategory | VARCHAR | Compute, Storage or Databases |
| ResourceId | VARCHAR | The specific resource |
| RegionId / RegionName | VARCHAR | Region code and readable name |
| BilledCost | DOUBLE | Invoice amount |
| EffectiveCost | DOUBLE | True cost after commitment discounts |
| ListCost | DOUBLE | Undiscounted price |
| x_Team | VARCHAR | Owning team (custom column) |

### dau  (90 rows)
| Column | Meaning |
|---|---|
| date | Calendar day (join key with ChargePeriodStart) |
| active_users | All active users that day |
| premium_users | Paying users |
| api_calls | Total API calls |

## Design decisions
- One table for both clouds: possible only because both are in the same FOCUS schema.
- DuckDB: no server needed, fast on columns, reads Parquet directly.
- Tables are stored, not views, so repeated queries are fast.
- The database path matches finopsflow_dbt/profiles.yml, so dbt reads the same file.

## Rule: one writer at a time
DuckDB allows only one process to write to the file. Close the database
connection (con.close()) before running dbt, or dbt will report a lock error.