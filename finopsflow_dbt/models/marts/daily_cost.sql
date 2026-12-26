-- Mart model: cost per day, provider, account and service category.
-- Grain: one row = one day x one provider x one account x one service category.

select
    provider_name || '|' || sub_account_id || '|' || service_category
        || '|' || cast(charge_date as varchar)   as daily_cost_key,
    charge_date,
    provider_name,
    sub_account_id,
    service_category,
    count(*)             as line_items,
    sum(billed_cost)     as billed_cost,
    sum(effective_cost)  as effective_cost,
    sum(list_cost)       as list_cost
from {{ ref('stg_focus_costs') }}
group by
    charge_date,
    provider_name,
    sub_account_id,
    service_category
