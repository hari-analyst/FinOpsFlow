import duckdb

# read_only=True: we only look, so we cannot change anything
con = duckdb.connect("data/finopsflow.duckdb", read_only=True)

print("=== 1. Tables and views in the database ===")
print(con.sql("""
    SELECT table_name, table_type
    FROM information_schema.tables
    WHERE table_schema = 'main'
    ORDER BY table_type, table_name
""").df())

print("\n=== 2. Row counts ===")
print(con.sql("""
    SELECT 'stg_focus_costs' AS model, COUNT(*) AS rows FROM stg_focus_costs
    UNION ALL
    SELECT 'stg_dau', COUNT(*) FROM stg_dau
""").df())

print("=== 3. Columns of stg_focus_costs (expect 19) ===")
cols = con.sql("DESCRIBE SELECT * FROM stg_focus_costs").df()[["column_name", "column_type"]]
print(cols)
print(f"Column count: {len(cols)}")

print("\n=== 4. Reconciliation: staging view vs raw table (the numbers must match) ===")
print(con.sql("""
    SELECT s.provider_name,
           ROUND(s.effective_cost, 2) AS in_staging,
           ROUND(r.effective_cost, 2) AS in_raw_table,
           s.effective_cost = r.effective_cost AS same
    FROM (SELECT provider_name, SUM(effective_cost) AS effective_cost
          FROM stg_focus_costs GROUP BY provider_name) s
    JOIN (SELECT ProviderName AS provider_name, SUM(EffectiveCost) AS effective_cost
          FROM focus_costs GROUP BY ProviderName) r
      ON s.provider_name = r.provider_name
    ORDER BY s.provider_name
""").df())

print("=== 5. Date range and billing months ===")
print(con.sql("""
    SELECT MIN(charge_date) AS first_day, MAX(charge_date) AS last_day,
           COUNT(DISTINCT charge_date) AS days,
           COUNT(DISTINCT billing_month) AS billing_months
    FROM stg_focus_costs
""").df())

print("=== 6. Problem check: every number should be 0 ===")
print(con.sql("""
    SELECT COUNT(*) FILTER (WHERE team IS NULL)            AS null_team,
           COUNT(*) FILTER (WHERE effective_cost IS NULL)  AS null_effective,
           COUNT(*) FILTER (WHERE charge_end <= charge_start) AS bad_time_range
    FROM stg_focus_costs
""").df())

print("=== 7. stg_dau preview ===")
print(con.sql("SELECT * FROM stg_dau ORDER BY usage_date LIMIT 3").df())

con.close()