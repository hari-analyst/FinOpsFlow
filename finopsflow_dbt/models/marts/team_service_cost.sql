-- Mart model: cost by month, team, provider and service category.
-- Grain: one row = one billing month x team x provider x service category.
-- Used in Week 4 for the Sankey diagram (total spend to services to teams).

select
    cast(billing_month as varchar) || '|' || team || '|' || provider_name
        || '|' || service_category               as team_service_key,
    billing_month,
    team,
    provider_name,
    service_category,
    count(*)             as line_items,
    sum(effective_cost)  as effective_cost
from {{ ref('stg_focus_costs') }}
group by
    billing_month,
    team,
    provider_name,
    service_category
