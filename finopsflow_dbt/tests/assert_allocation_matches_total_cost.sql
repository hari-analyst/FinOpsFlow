-- Fails (returns rows) if the allocated cost of both tiers does not add up
-- to that day's real cloud cost. Allocation must never create or lose money.
select
    d.charge_date,
    d.cloud_cost,
    a.allocated_total
from {{ ref('daily_unit_cost') }} d
join (
    select charge_date, sum(allocated_cost) as allocated_total
    from {{ ref('daily_user_allocation') }}
    group by charge_date
) a
    on d.charge_date = a.charge_date
where abs(d.cloud_cost - a.allocated_total) > 0.01
