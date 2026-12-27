import duckdb

con = duckdb.connect("data/finopsflow.duckdb", read_only=True)

print("=== 1. Row counts (expect 180 = 90 days x 2 tiers, and 72 = 3 months x 4 teams x 2 clouds x 3 categories) ===")
print(con.sql("""
    SELECT 'daily_user_allocation' AS model, COUNT(*) AS rows FROM daily_user_allocation
    UNION ALL
    SELECT 'team_service_cost', COUNT(*) FROM team_service_cost
""").df())

print("=== 2. Golden rule: allocated cost must equal the real cloud cost ===")
print(con.sql("""
    SELECT ROUND(SUM(a.allocated_cost), 2) AS allocated_total,
           ROUND((SELECT SUM(effective_cost) FROM focus_costs_check), 2) AS real_total,
           ROUND(SUM(a.allocated_cost) - (SELECT SUM(effective_cost) FROM focus_costs_check), 6) AS difference
    FROM daily_user_allocation a
""".replace("focus_costs_check", "stg_focus_costs")).df())

print("=== 3. Weight check: shared cost per premium user / per free user (must be exactly 3.0) ===")
print(con.sql("""
    SELECT ROUND(AVG(p.allocated_shared_cost / p.users) / AVG(f.allocated_shared_cost / f.users), 4) AS ratio
    FROM daily_user_allocation p
    JOIN daily_user_allocation f ON p.charge_date = f.charge_date
    WHERE p.user_tier = 'premium' AND f.user_tier = 'free'
""").df())

print("=== 4. One sample day (20 Oct), both tiers ===")
print(con.sql("""
    SELECT user_tier, users,
           ROUND(allocated_shared_cost, 0) AS shared_cost,
           ROUND(allocated_other_cost, 0)  AS storage_cost,
           ROUND(allocated_cost, 0)        AS total_cost,
           ROUND(cost_per_user, 3)         AS cost_per_user
    FROM daily_user_allocation
    WHERE charge_date = DATE '2026-10-20'
    ORDER BY user_tier DESC
""").df())

print("=== 5. Cost per user by tier, before vs after the 15 Oct deployment (burst days left out) ===")
tier = con.sql("""
    SELECT user_tier,
           CASE WHEN charge_date < DATE '2026-10-15' THEN '1. Before' ELSE '2. After' END AS period,
           ROUND(AVG(cost_per_user), 3) AS avg_cost_per_user
    FROM daily_user_allocation
    WHERE charge_date NOT BETWEEN DATE '2026-11-05' AND DATE '2026-11-07'
    GROUP BY user_tier, period
    ORDER BY user_tier DESC, period
""").df()
print(tier)
for t in ("premium", "free"):
    b = tier[(tier.user_tier == t) & (tier.period == "1. Before")]["avg_cost_per_user"].iloc[0]
    a = tier[(tier.user_tier == t) & (tier.period == "2. After")]["avg_cost_per_user"].iloc[0]
    print(f"{t}: cost per user rose {100 * (a / b - 1):.1f}%")

print("\n=== 6. Top 6 team and service combinations by cost (Sankey preparation) ===")
print(con.sql("""
    SELECT team, provider_name, service_category, ROUND(SUM(effective_cost), 0) AS effective_cost
    FROM team_service_cost
    GROUP BY team, provider_name, service_category
    ORDER BY effective_cost DESC
    LIMIT 6
""").df())

con.close()