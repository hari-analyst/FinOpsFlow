# Data Sources

All datasets are synthetic, generated with fixed random seeds so every run
produces identical data. Period: 1 Sep 2026 to 29 Nov 2026 (90 days).

| File | Rows | Generator | Format |
|---|---|---|---|
| aws_cur.parquet | 4,950,000 | data_generation/generate_aws_cur.py | AWS Cost and Usage Report style |
| azure_billing.parquet | 4,950,000 | data_generation/generate_azure_billing.py | Azure billing export style |
| dau.parquet | 90 | data_generation/generate_dau.py | One row per day |

## Planted events (used for dashboards and anomaly detection)

1. **Bad deployment, 15 Oct 2026:** EC2 (AWS) and Virtual Machines (Azure)
   costs increase by 40% and stay high.
2. **Cost burst, 5 to 7 Nov 2026:** one expensive GPU machine in each cloud
   is forced into 3,000 extra rows per day, causing a sudden spike.

## Why the clouds look different

AWS and Azure use different column names, timestamp granularity and discount
models. AWS uses Savings Plans (SavingsPlanEffectiveCost); Azure uses
Reservations (billed cost is 0, effective cost is not). The FOCUS
normalization step maps both into one schema with BilledCost and EffectiveCost.

## DAU dataset columns

- date: calendar day (join key)
- active_users: all active users that day
- premium_users: paying users (about 30%)
- api_calls: total API calls that day

Unit economics: cost per premium user = daily cloud cost / premium_users.