# Normalization Audit: AWS EC2 vs Azure Virtual Machines

Generated: 2026-12-26 by benchmark/normalization_audit.py  
Source tables: data/raw/aws_cur.parquet, data/raw/azure_billing.parquet, focus_costs (DuckDB)

## Goal
Prove that an AWS EC2 cost and an Azure VM cost map to the identical FOCUS schema.

## Rows chosen
- AWS: EC2 resource `i-010659ebc5b6`, Savings Plan covered usage on 2026-10-20 00:00:00.
- Azure: Virtual Machines resource `/subscriptions/aaaa1111-0000-4000-8000-000000000001/resourceGroups/rg-0118/providers/VirtualMachines/vm-0118c1daef`, Reservation covered usage on 2026-10-20.

## Step 1: AWS EC2 row, raw to FOCUS

| FOCUS column | Raw source and value | Rule | FOCUS value |
|---|---|---|---|
| ProviderName | (no raw column) | constant 'AWS' | AWS |
| BillingAccountId | bill/PayerAccountId = 111122223333 | direct copy | 111122223333 |
| SubAccountId | lineItem/UsageAccountId = 111122223333 | direct copy | 111122223333 |
| BillingCurrency | lineItem/CurrencyCode = USD | direct copy | USD |
| BillingPeriodStart | lineItem/UsageStartDate = 2026-10-20 00:00:00 | first day of that month | 2026-10-01 00:00:00 |
| BillingPeriodEnd | lineItem/UsageStartDate = 2026-10-20 00:00:00 | first day of next month | 2026-11-01 00:00:00 |
| ChargePeriodStart | lineItem/UsageStartDate = 2026-10-20 00:00:00 | direct copy | 2026-10-20 00:00:00 |
| ChargePeriodEnd | lineItem/UsageEndDate = 2026-10-20 01:00:00 | direct copy | 2026-10-20 01:00:00 |
| ChargeCategory | (no raw column) | constant 'Usage' | Usage |
| PricingCategory | lineItem/LineItemType = SavingsPlanCoveredUsage | SavingsPlanCoveredUsage becomes Committed | Committed |
| ServiceName | product/ProductName = Amazon Elastic Compute Cloud | direct copy | Amazon Elastic Compute Cloud |
| ServiceCategory | product/ProductName = Amazon Elastic Compute Cloud | EC2 becomes Compute | Compute |
| ResourceId | lineItem/ResourceId = i-010659ebc5b6 | direct copy | i-010659ebc5b6 |
| RegionId | product/region = ap-south-1 | direct copy | ap-south-1 |
| RegionName | product/region = ap-south-1 | code becomes readable name | Asia Pacific (Mumbai) |
| BilledCost | lineItem/UnblendedCost = 0.430694 | direct copy (the invoice) | 0.430694 |
| EffectiveCost | savingsPlan/SavingsPlanEffectiveCost = 0.310100 | Savings Plan cost when covered | 0.310100 |
| ListCost | pricing/publicOnDemandCost = 0.430694 | direct copy (undiscounted) | 0.430694 |
| x_Team | resourceTags/user:team = Search | direct copy | Search |

## Step 2: Azure VM row, raw to FOCUS

| FOCUS column | Raw source and value | Rule | FOCUS value |
|---|---|---|---|
| ProviderName | (no raw column) | constant 'Azure' | Azure |
| BillingAccountId | BillingAccountId = AZ-BILL-0001 | direct copy | AZ-BILL-0001 |
| SubAccountId | SubscriptionId = aaaa1111-0000-4000-8000-000000000001 | subscription becomes sub-account | aaaa1111-0000-4000-8000-000000000001 |
| BillingCurrency | BillingCurrencyCode = USD | direct copy | USD |
| BillingPeriodStart | Date = 2026-10-20 | first day of that month | 2026-10-01 00:00:00 |
| BillingPeriodEnd | Date = 2026-10-20 | first day of next month | 2026-11-01 00:00:00 |
| ChargePeriodStart | Date = 2026-10-20 | midnight of that day (Azure has no hour) | 2026-10-20 00:00:00 |
| ChargePeriodEnd | Date = 2026-10-20 | midnight of the next day | 2026-10-21 00:00:00 |
| ChargeCategory | (no raw column) | constant 'Usage' | Usage |
| PricingCategory | PricingModel = Reservation | Reservation becomes Committed | Committed |
| ServiceName | MeterCategory = Virtual Machines | meter category becomes service name | Virtual Machines |
| ServiceCategory | MeterCategory = Virtual Machines | Virtual Machines becomes Compute | Compute |
| ResourceId | ResourceId = /subscriptions/aaaa1111-0000-4000-8000-000000000001/resourceGroups/rg-0118/providers/VirtualMachines/vm-0118c1daef | direct copy (long Azure path) | /subscriptions/aaaa1111-0000-4000-8000-000000000001/resourceGroups/rg-0118/providers/VirtualMachines/vm-0118c1daef |
| RegionId | ResourceLocation = centralindia | direct copy | centralindia |
| RegionName | ResourceLocation = centralindia | code becomes readable name | Central India |
| BilledCost | CostInBillingCurrency = 0.000000 | direct copy (0 for reserved usage) | 0.000000 |
| EffectiveCost | Quantity = 0.203600, EffectivePrice = 0.141961 | Quantity x EffectivePrice | 0.028903 |
| ListCost | Quantity = 0.203600, PayGPrice = 0.202802 | Quantity x PayGPrice | 0.041290 |
| x_Team | Tags = {"team": "Recommendations"} | team value read from the JSON tags | Recommendations |

## Step 3: The two FOCUS rows side by side

| FOCUS column | AWS EC2 | Azure VM |
|---|---|---|
| ProviderName | AWS | Azure |
| BillingAccountId | 111122223333 | AZ-BILL-0001 |
| SubAccountId | 111122223333 | aaaa1111-0000-4000-8000-000000000001 |
| BillingCurrency | USD | USD |
| BillingPeriodStart | 2026-10-01 00:00:00 | 2026-10-01 00:00:00 |
| BillingPeriodEnd | 2026-11-01 00:00:00 | 2026-11-01 00:00:00 |
| ChargePeriodStart | 2026-10-20 00:00:00 | 2026-10-20 00:00:00 |
| ChargePeriodEnd | 2026-10-20 01:00:00 | 2026-10-21 00:00:00 |
| ChargeCategory | Usage | Usage |
| PricingCategory | Committed | Committed |
| ServiceName | Amazon Elastic Compute Cloud | Virtual Machines |
| ServiceCategory | Compute | Compute |
| ResourceId | i-010659ebc5b6 | /subscriptions/aaaa1111-0000-4000-8000-000000000001/resourceGroups/rg-0118/providers/VirtualMachines/vm-0118c1daef |
| RegionId | ap-south-1 | centralindia |
| RegionName | Asia Pacific (Mumbai) | Central India |
| BilledCost | 0.430694 | 0.000000 |
| EffectiveCost | 0.310100 | 0.028903 |
| ListCost | 0.430694 | 0.041290 |
| x_Team | Search | Recommendations |

## Result
**IDENTICAL: both rows have the same 19 FOCUS columns, same names, same order.**

## What the cost columns show
- AWS EC2 (Savings Plan): BilledCost 0.4307, EffectiveCost 0.3101, ListCost 0.4307. The effective cost is lower than the invoice because of the commitment discount.
- Azure VM (Reservation): BilledCost 0.0000, EffectiveCost 0.0289, ListCost 0.0413. The invoice shows 0 because the reservation was prepaid, but the usage has a real cost.
- FOCUS keeps both BilledCost and EffectiveCost, so the two different discount models can be compared fairly.
