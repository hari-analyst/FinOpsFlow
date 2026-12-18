# FOCUS Column Mapping: Azure

Source: data/raw/azure_billing.parquet (Azure billing export style)
Output: data/focus/focus_azure.parquet (FOCUS 1.0 core subset, 19 columns)
Script: focus_engine/normalize_azure.py
Check : focus_engine/validate_focus.py (AWS and Azure schemas match)

| FOCUS column | Azure source | Rule |
|---|---|---|
| ProviderName | none | Constant 'Azure' |
| BillingAccountId | BillingAccountId | Direct copy |
| SubAccountId | SubscriptionId | Direct copy |
| BillingCurrency | BillingCurrencyCode | Direct copy |
| BillingPeriodStart | Date | First day of that month |
| BillingPeriodEnd | Date | First day of the next month |
| ChargePeriodStart | Date | Midnight of that day |
| ChargePeriodEnd | Date | Midnight of the next day (Azure has no hour) |
| ChargeCategory | none | Constant 'Usage' |
| PricingCategory | PricingModel | Reservation = Committed, else Standard |
| ServiceName | MeterCategory | Direct copy |
| ServiceCategory | MeterCategory | Virtual Machines and Functions = Compute; Storage = Storage; Azure SQL Database and Azure Cosmos DB = Databases |
| ResourceId | ResourceId | Direct copy |
| RegionId | ResourceLocation | Direct copy |
| RegionName | ResourceLocation | centralindia = Central India; eastus = East US; westeurope = West Europe |
| BilledCost | CostInBillingCurrency | Direct copy (0 for reserved usage) |
| EffectiveCost | Quantity, EffectivePrice | Quantity x EffectivePrice |
| ListCost | Quantity, PayGPrice | Quantity x PayGPrice |
| x_Team | Tags | team value from the JSON text |

## Differences handled during normalization

| Difference | AWS | Azure | Solution |
|---|---|---|---|
| Time granularity | Hourly timestamp | Date only | Charge runs midnight to next midnight |
| Commitment discount | Savings Plan | Reservation | Both labelled Committed |
| Tags | Plain column | JSON text | json_extract_string |
| Cost fields | Cost per line | Price per unit | Quantity x price |

## BilledCost vs EffectiveCost across clouds

AWS: EffectiveCost is lower than BilledCost (Savings Plan discount).
Azure: EffectiveCost is higher than BilledCost, because reserved usage is
prepaid, so the invoice shows 0 while the usage still has a real cost.