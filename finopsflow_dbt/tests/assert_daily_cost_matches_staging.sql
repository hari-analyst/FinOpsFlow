-- Fails (returns a row) if daily_cost and staging disagree on total effective cost
select
    m.total as mart_total,
    s.total as staging_total
from (select sum(effective_cost) as total from {{ ref('daily_cost') }}) m
cross join (select sum(effective_cost) as total from {{ ref('stg_focus_costs') }}) s
where abs(m.total - s.total) > 1
