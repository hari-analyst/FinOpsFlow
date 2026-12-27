-- Mart model: allocate cloud cost across user tiers.
-- Grain: one row = one day x one user tier (premium or free).
--
-- Shared cost (compute and databases) is split by weighted users:
--   a premium user counts premium_weight times a free user.
-- Other cost (storage) is split equally per active user.
-- The allocated costs of both tiers add up exactly to that day's cloud cost.

with cost as (

    select
        charge_date,
        sum(case when service_category in ('Compute', 'Databases')
                 then effective_cost else 0 end)  as shared_cost,
        sum(case when service_category not in ('Compute', 'Databases')
                 then effective_cost else 0 end)  as other_cost
    from {{ ref('daily_cost') }}
    group by charge_date

),

users as (

    select
        usage_date,
        active_users,
        premium_users,
        active_users - premium_users as free_users
    from {{ ref('stg_dau') }}

),

base as (

    select
        c.charge_date,
        c.shared_cost,
        c.other_cost,
        u.active_users,
        u.premium_users,
        u.free_users,
        u.free_users * 1.0 + u.premium_users * {{ var('premium_weight') }} as weighted_users
    from cost c
    join users u
        on c.charge_date = u.usage_date

),

tiers as (

    select
        charge_date, 'premium' as user_tier, premium_users as users,
        {{ var('premium_weight') }} * 1.0 as weight,
        shared_cost, other_cost, active_users, weighted_users
    from base

    union all

    select
        charge_date, 'free' as user_tier, free_users as users,
        1.0 as weight,
        shared_cost, other_cost, active_users, weighted_users
    from base

),

allocated as (

    select
        charge_date,
        user_tier,
        users,
        shared_cost * users * weight / weighted_users  as allocated_shared_cost,
        other_cost  * users / active_users             as allocated_other_cost
    from tiers

)

select
    cast(charge_date as varchar) || '|' || user_tier   as allocation_key,
    charge_date,
    user_tier,
    users,
    allocated_shared_cost,
    allocated_other_cost,
    allocated_shared_cost + allocated_other_cost       as allocated_cost,
    (allocated_shared_cost + allocated_other_cost) / users as cost_per_user
from allocated
