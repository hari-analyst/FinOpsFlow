-- Mart model: unit economics. One row per day.
-- Total cloud cost divided by the business metrics from the DAU data.

with cost as (
    select
        charge_date,
        sum(effective_cost) as cloud_cost
    from {{ ref('daily_cost') }}
    group by charge_date
)

select
    c.charge_date,
    c.cloud_cost,
    d.active_users,
    d.premium_users,
    d.api_calls,
    c.cloud_cost / d.active_users          as cost_per_active_user,
    c.cloud_cost / d.premium_users         as cost_per_premium_user,
    (c.cloud_cost / d.api_calls) * 1000    as cost_per_1000_api_calls
from cost c
join {{ ref('stg_dau') }} d
    on c.charge_date = d.usage_date
