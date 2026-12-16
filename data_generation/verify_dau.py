import duckdb                                    # our database engine

con = duckdb.connect()                           # temporary in-memory database

print("--- 1. DAU file preview ---")
print(con.sql("""
    SELECT MIN(date) AS first_day, MAX(date) AS last_day,
           COUNT(*) AS days,
           ROUND(AVG(active_users), 0) AS avg_active,
           ROUND(AVG(premium_users), 0) AS avg_premium
    FROM 'data/raw/dau.parquet'
""").df())

print("--- 2. Cost per premium user: before vs after the Oct 15 deployment ---")
print(con.sql("""
    WITH aws AS (                                              -- AWS cost per day
        SELECT CAST("lineItem/UsageStartDate" AS DATE) AS day,
               SUM("lineItem/UnblendedCost") AS cost
        FROM 'data/raw/aws_cur.parquet'
        GROUP BY day
    ),
    azure AS (                                                 -- Azure cost per day
        SELECT "Date" AS day,
               SUM("Quantity" * "EffectivePrice") AS cost
        FROM 'data/raw/azure_billing.parquet'
        GROUP BY day
    ),
    total AS (                                                 -- both clouds combined per day
        SELECT aws.day, aws.cost + azure.cost AS cloud_cost
        FROM aws JOIN azure ON aws.day = azure.day
    )
    SELECT CASE WHEN t.day < DATE '2026-10-15'
                THEN '1. Before Oct 15' ELSE '2. After Oct 15' END AS period,
           ROUND(AVG(t.cloud_cost), 0)                    AS avg_daily_cost,
           ROUND(AVG(d.premium_users), 0)                 AS avg_premium_users,
           ROUND(AVG(t.cloud_cost / d.premium_users), 3)  AS cost_per_premium_user
    FROM total t
    JOIN 'data/raw/dau.parquet' d ON t.day = d.date        -- match by date
    WHERE t.day NOT BETWEEN DATE '2026-11-05' AND DATE '2026-11-07'   -- leave out the burst
    GROUP BY period
    ORDER BY period
""").df())