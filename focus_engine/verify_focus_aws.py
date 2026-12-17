import duckdb

con = duckdb.connect()
path = "data/focus/focus_aws.parquet"

print("--- 1. Row count (expect 4,950,000) ---")
print(con.sql(f"SELECT COUNT(*) AS total_rows FROM '{path}'").df())

print("--- 2. Columns and types (expect 19) ---")
print(con.sql(f"DESCRIBE SELECT * FROM '{path}'").df()[["column_name", "column_type"]])

print("--- 3. Totals: effective cost should be LOWER than billed cost ---")
print(con.sql(f"""
    SELECT ROUND(SUM(BilledCost), 0)    AS billed,
           ROUND(SUM(EffectiveCost), 0) AS effective,
           ROUND(SUM(ListCost), 0)      AS list,
           ROUND(100 * (1 - SUM(EffectiveCost) / SUM(BilledCost)), 2) AS pct_saved
    FROM '{path}'
""").df())

print("--- 4. Rows and cost by ServiceCategory ---")
print(con.sql(f"""
    SELECT ServiceCategory, COUNT(*) AS rows, ROUND(SUM(EffectiveCost), 0) AS effective_cost
    FROM '{path}'
    GROUP BY ServiceCategory
    ORDER BY effective_cost DESC
""").df())

print("--- 5. Problem check: every number below should be 0 ---")
print(con.sql(f"""
    SELECT COUNT(*) FILTER (WHERE BilledCost IS NULL)          AS null_billed,
           COUNT(*) FILTER (WHERE EffectiveCost IS NULL)       AS null_effective,
           COUNT(*) FILTER (WHERE x_Team IS NULL)              AS null_team,
           COUNT(*) FILTER (WHERE ServiceCategory = 'Other')   AS unmapped_category,
           COUNT(*) FILTER (WHERE RegionName = 'Other')        AS unmapped_region
    FROM '{path}'
""").df())

print("--- 6. Three Savings Plan rows: billed vs effective ---")
print(con.sql(f"""
    SELECT ServiceName, PricingCategory,
           ROUND(BilledCost, 4) AS billed, ROUND(EffectiveCost, 4) AS effective
    FROM '{path}'
    WHERE PricingCategory = 'Committed'
    LIMIT 3
""").df())