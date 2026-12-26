-- Fails (returns rows) if effective or billed cost is above the undiscounted list price.
-- The tiny margin allows for rounding in the source data.
select *
from {{ ref('stg_focus_costs') }}
where effective_cost > list_cost + 0.000001
   or billed_cost    > list_cost + 0.000001
limit 10
