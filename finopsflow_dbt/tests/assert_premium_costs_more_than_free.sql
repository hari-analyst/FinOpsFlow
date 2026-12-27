-- Fails (returns rows) on any day where a premium user is not more expensive than a free user.
-- With premium_weight above 1 this must never happen.
select
    p.charge_date,
    p.cost_per_user as premium_cost_per_user,
    f.cost_per_user as free_cost_per_user
from {{ ref('daily_user_allocation') }} p
join {{ ref('daily_user_allocation') }} f
    on p.charge_date = f.charge_date
where p.user_tier = 'premium'
  and f.user_tier = 'free'
  and p.cost_per_user <= f.cost_per_user
