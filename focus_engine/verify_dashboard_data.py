import duckdb

# The tables and columns that dashboard/app.py reads
REQUIRED = {
    "focus_costs": ["EffectiveCost", "ChargePeriodStart"],
    "daily_cost": ["charge_date", "provider_name", "service_category", "effective_cost", "billed_cost"],
    "daily_unit_cost": ["charge_date", "cloud_cost", "premium_users", "cost_per_premium_user"],
    "daily_user_allocation": ["charge_date", "user_tier", "users", "allocated_cost", "cost_per_user"],
    "team_service_cost": ["billing_month", "team", "provider_name", "service_category", "effective_cost"],
}

con = duckdb.connect("data/finopsflow.duckdb", read_only=True)
all_ok = True

print(f"{'table':<24}{'rows':>12}   status")
for table, columns in REQUIRED.items():
    try:
        have = {row[0] for row in con.sql(f"DESCRIBE SELECT * FROM {table}").fetchall()}
        rows = con.sql(f"SELECT COUNT(*) FROM {table}").fetchall()[0][0]
    except Exception as error:
        print(f"{table:<24}{'-':>12}   MISSING TABLE ({str(error).splitlines()[0]})")
        all_ok = False
        continue
    missing = [c for c in columns if c not in have]
    if missing or rows == 0:
        print(f"{table:<24}{rows:>12,}   PROBLEM missing columns: {missing}")
        all_ok = False
    else:
        print(f"{table:<24}{rows:>12,}   OK")

con.close()
print("\nREADY: the dashboard can run." if all_ok else "\nNOT READY: run dbt run from the finopsflow_dbt folder, then try again.")