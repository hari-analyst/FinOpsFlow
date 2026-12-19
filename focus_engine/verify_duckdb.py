import duckdb

# read_only=True: we only look, so we cannot accidentally change anything
con = duckdb.connect("data/finopsflow.duckdb", read_only=True)

print("=== 1. Tables in the database ===")
print(con.sql("SHOW TABLES").df())

print("\n=== 2. Rows by provider (expect 4,950,000 each) ===")
print(con.sql("""
    SELECT ProviderName, COUNT(*) AS rows
    FROM focus_costs
    GROUP BY ProviderName
    ORDER BY ProviderName
""").df())

print("=== 3. Date range ===")
print(con.sql("""
    SELECT MIN(ChargePeriodStart) AS first_charge,
           MAX(ChargePeriodStart) AS last_charge
    FROM focus_costs
""").df())

print("=== 4. Rows per billing month (both clouds together) ===")
print(con.sql("""
    SELECT strftime(BillingPeriodStart, '%Y-%m') AS month,
           COUNT(*) AS rows
    FROM focus_costs
    GROUP BY month
    ORDER BY month
""").df())

print("=== 5. One query across both clouds: effective cost by month and provider ===")
print(con.sql("""
    SELECT strftime(ChargePeriodStart, '%Y-%m') AS month,
           ProviderName,
           ROUND(SUM(EffectiveCost), 0) AS effective_cost
    FROM focus_costs
    GROUP BY month, ProviderName
    ORDER BY month, ProviderName
""").df())

print("=== 6. Reconciliation: database totals vs Parquet file totals ===")
print(con.sql("""
    SELECT 'AWS' AS provider,
           ROUND((SELECT SUM(EffectiveCost) FROM focus_costs WHERE ProviderName = 'AWS'), 2) AS in_database,
           ROUND((SELECT SUM(EffectiveCost) FROM 'data/focus/focus_aws.parquet'), 2) AS in_parquet
    UNION ALL
    SELECT 'Azure',
           ROUND((SELECT SUM(EffectiveCost) FROM focus_costs WHERE ProviderName = 'Azure'), 2),
           ROUND((SELECT SUM(EffectiveCost) FROM 'data/focus/focus_azure.parquet'), 2)
""").df())

print("=== 7. dau table preview ===")
print(con.sql("SELECT * FROM dau ORDER BY date LIMIT 3").df())

con.close()