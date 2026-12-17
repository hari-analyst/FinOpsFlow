# FOCUS Column Mapping: AWS

Source: data/raw/aws_cur.parquet (AWS Cost and Usage Report style)
Output: data/focus/focus_aws.parquet (FOCUS 1.0 core subset, 19 columns)
Script: focus_engine/normalize_aws.py

| FOCUS column | AWS source | Rule |
|---|---|---|
| ProviderName | none | Constant 'AWS' |
| BillingAccountId | bill/PayerAccountId | Direct copy |
| SubAccountId | lineItem/UsageAccountId | Direct copy |
| BillingCurrency | lineItem/CurrencyCode | Direct copy |
| BillingPeriodStart | lineItem/UsageStartDate | First day of that month |
| BillingPeriodEnd | lineItem/UsageStartDate | First day of the next month |
| ChargePeriodStart | lineItem/UsageStartDate | Direct copy, as TIMESTAMP |
| ChargePeriodEnd | lineItem/UsageEndDate | Direct copy, as TIMESTAMP |
| ChargeCategory | none | Constant 'Usage' |
| PricingCategory | lineItem/LineItemType | SavingsPlanCoveredUsage = Committed, else Standard |
| ServiceName | product/ProductName | Direct copy |
| ServiceCategory | product/ProductName | EC2 and Lambda = Compute; S3 = Storage; RDS and DynamoDB = Databases |
| ResourceId | lineItem/ResourceId | Direct copy |
| RegionId | product/region | Direct copy |
| RegionName | product/region | ap-south-1 = Asia Pacific (Mumbai); us-east-1 = US East (N. Virginia); eu-west-1 = Europe (Ireland) |
| BilledCost | lineItem/UnblendedCost | Direct copy (what the invoice says) |
| EffectiveCost | savingsPlan/SavingsPlanEffectiveCost | Savings Plan cost when covered, else UnblendedCost |
| ListCost | pricing/publicOnDemandCost | Direct copy (undiscounted price) |
| x_Team | resourceTags/user:team | Direct copy. Custom column, so it starts with x_ |

## Key idea: BilledCost vs EffectiveCost

For normal usage they are equal. For Savings Plan usage, EffectiveCost is 28% lower
than BilledCost. Overall, EffectiveCost is about 5.6% below BilledCost.