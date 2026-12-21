-- Staging model: one row per day with the business metrics.

select
    cast("date" as date)   as usage_date,
    active_users,
    premium_users,
    api_calls
from {{ source('finopsflow', 'dau') }}
