-- Mart: unit economics. One row per day.
-- Total daily cloud cost (both clouds) joined with the daily user numbers.

with daily as (
    select
        charge_date,
        sum(effective_cost) as cloud_cost
    from {{ ref('daily_cost') }}
    group by charge_date
)

select
    d.charge_date,
    d.cloud_cost,
    u.active_users,
    u.premium_users,
    u.api_calls,
    d.cloud_cost / u.premium_users          as cost_per_premium_user,
    d.cloud_cost / u.active_users           as cost_per_active_user,
    d.cloud_cost / u.api_calls * 1000       as cost_per_1000_api_calls
from daily d
join {{ ref('stg_dau') }} u
    on d.charge_date = u.usage_date
