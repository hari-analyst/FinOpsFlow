-- Staging model: light cleaning of the FOCUS table.
-- Renames columns to snake_case, fixes types, adds a plain charge_date.
-- No business logic here. That belongs in the marts layer.

select
    ProviderName                           as provider_name,
    BillingAccountId                       as billing_account_id,
    SubAccountId                           as sub_account_id,
    BillingCurrency                        as billing_currency,
    cast(BillingPeriodStart as date)       as billing_month,
    cast(ChargePeriodStart  as timestamp)  as charge_start,
    cast(ChargePeriodEnd    as timestamp)  as charge_end,
    cast(ChargePeriodStart  as date)       as charge_date,
    ChargeCategory                         as charge_category,
    PricingCategory                        as pricing_category,
    ServiceName                            as service_name,
    ServiceCategory                        as service_category,
    ResourceId                             as resource_id,
    RegionId                               as region_id,
    RegionName                             as region_name,
    cast(BilledCost    as double)          as billed_cost,
    cast(EffectiveCost as double)          as effective_cost,
    cast(ListCost      as double)          as list_cost,
    x_Team                                 as team
from {{ source('finopsflow', 'focus_costs') }}
