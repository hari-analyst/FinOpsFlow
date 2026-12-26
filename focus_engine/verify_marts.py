import duckdb

con = duckdb.connect("data/finopsflow.duckdb", read_only=True)

print("=== 1. What dbt built ===")
print(con.sql("""
    SELECT table_name, table_type
    FROM information_schema.tables
    WHERE table_schema = 'main'
    ORDER BY table_type, table_name
""").df())

print("\n=== 2. daily_cost: size and grain (expect about 1,890 rows, 90 days, 7 accounts, 3 categories) ===")
print(con.sql("""
    SELECT COUNT(*) AS rows,
           COUNT(DISTINCT charge_date) AS days,
           COUNT(DISTINCT provider_name || sub_account_id) AS accounts,
           COUNT(DISTINCT service_category) AS categories
    FROM daily_cost
""").df())

print("=== 3. Reconciliation: mart vs staging vs raw table (all three must match) ===")
print(con.sql("""
    SELECT provider_name,
           ROUND(SUM(effective_cost), 2) AS in_mart,
           ROUND((SELECT SUM(effective_cost) FROM stg_focus_costs s
                  WHERE s.provider_name = d.provider_name), 2) AS in_staging,
           ROUND((SELECT SUM(EffectiveCost) FROM focus_costs f
                  WHERE f.ProviderName = d.provider_name), 2) AS in_raw_table
    FROM daily_cost d
    GROUP BY provider_name
    ORDER BY provider_name
""").df())

print("=== 4. Effective cost by service category ===")
print(con.sql("""
    SELECT service_category, ROUND(SUM(effective_cost), 0) AS effective_cost
    FROM daily_cost
    GROUP BY service_category
    ORDER BY effective_cost DESC
""").df())

print("=== 5. The 5 most expensive account-days (the burst should show up) ===")
print(con.sql("""
    SELECT charge_date, provider_name, sub_account_id, service_category,
           ROUND(effective_cost, 0) AS effective_cost
    FROM daily_cost
    ORDER BY effective_cost DESC
    LIMIT 5
""").df())

print("=== 6. Total daily cost around the two planted events ===")
print(con.sql("""
    SELECT charge_date, ROUND(cloud_cost, 0) AS cloud_cost, premium_users,
           ROUND(cost_per_premium_user, 3) AS cost_per_premium_user
    FROM daily_unit_cost
    WHERE charge_date BETWEEN DATE '2026-10-13' AND DATE '2026-10-17'
       OR charge_date BETWEEN DATE '2026-11-04' AND DATE '2026-11-08'
    ORDER BY charge_date
""").df())

print("=== 7. Cost per premium user before vs after the 15 Oct deployment (burst days left out) ===")
unit = con.sql("""
    SELECT CASE WHEN charge_date < DATE '2026-10-15'
                THEN '1. Before Oct 15' ELSE '2. After Oct 15' END AS period,
           ROUND(AVG(cloud_cost), 0)            AS avg_daily_cost,
           ROUND(AVG(premium_users), 0)         AS avg_premium_users,
           ROUND(AVG(cost_per_premium_user), 3) AS cost_per_premium_user
    FROM daily_unit_cost
    WHERE charge_date NOT BETWEEN DATE '2026-11-05' AND DATE '2026-11-07'
    GROUP BY period
    ORDER BY period
""").df()
print(unit)
before, after = unit["cost_per_premium_user"].iloc[0], unit["cost_per_premium_user"].iloc[1]
print(f"Cost per premium user rose {100 * (after / before - 1):.1f}% after the deployment")

con.close()