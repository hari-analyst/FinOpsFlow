import duckdb

con = duckdb.connect()
AWS = "data/focus/focus_aws.parquet"
AZURE = "data/focus/focus_azure.parquet"


def schema(path):
    """Return a list of (column_name, column_type) for a Parquet file."""
    rows = con.sql(f"DESCRIBE SELECT * FROM '{path}'").fetchall()
    return [(r[0], r[1]) for r in rows]          # r[0] = name, r[1] = type


aws_schema = schema(AWS)
azure_schema = schema(AZURE)

print("=== 1. Column names and types, side by side ===")
for i in range(max(len(aws_schema), len(azure_schema))):
    a = aws_schema[i] if i < len(aws_schema) else ("-", "-")
    z = azure_schema[i] if i < len(azure_schema) else ("-", "-")
    flag = "OK " if a == z else "DIFF"
    print(f"{flag} {a[0]:<20} {a[1]:<10} | {z[0]:<20} {z[1]:<10}")

print("\n=== 2. Schema check ===")
if aws_schema == azure_schema:
    print(f"PASS: both files have the same {len(aws_schema)} columns, in the same order, with the same types.")
else:
    print("FAIL: the schemas differ. See the DIFF lines above.")

print("\n=== 3. Combine both files (UNION ALL) and count by provider ===")
print(con.sql(f"""
    SELECT ProviderName, COUNT(*) AS rows,
           ROUND(SUM(BilledCost), 0)    AS billed,
           ROUND(SUM(EffectiveCost), 0) AS effective,
           ROUND(SUM(ListCost), 0)      AS list_cost
    FROM (SELECT * FROM '{AWS}' UNION ALL SELECT * FROM '{AZURE}')
    GROUP BY ProviderName
    ORDER BY ProviderName
""").df())

print("=== 4. Problem check on Azure: every number should be 0 ===")
print(con.sql(f"""
    SELECT COUNT(*) FILTER (WHERE x_Team IS NULL)             AS null_team,
           COUNT(*) FILTER (WHERE ServiceCategory = 'Other')  AS unmapped_category,
           COUNT(*) FILTER (WHERE RegionName = 'Other')       AS unmapped_region,
           COUNT(*) FILTER (WHERE ChargePeriodEnd <= ChargePeriodStart) AS bad_time_range
    FROM '{AZURE}'
""").df())

print("=== 5. Azure Reservation rows: billed 0 but effective cost above 0 ===")
print(con.sql(f"""
    SELECT PricingCategory,
           ROUND(SUM(BilledCost), 0)    AS billed,
           ROUND(SUM(EffectiveCost), 0) AS effective
    FROM '{AZURE}'
    GROUP BY PricingCategory
    ORDER BY PricingCategory
""").df())

print("=== 6. Teams extracted from the JSON tags ===")
print(con.sql(f"SELECT x_Team, COUNT(*) AS rows FROM '{AZURE}' GROUP BY x_Team ORDER BY x_Team").df())