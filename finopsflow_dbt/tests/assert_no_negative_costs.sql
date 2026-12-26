-- Fails (returns rows) if any cost is below zero
select *
from {{ ref('stg_focus_costs') }}
where effective_cost < 0
   or billed_cost < 0
   or list_cost < 0
limit 10
