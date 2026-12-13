import duckdb

con = duckdb.connect()
path = "data/raw/aws_cur.parquet"

print("--- Total rows ---")
print(con.sql(f"SELECT COUNT(*) AS total_rows FROM '{path}'").df())

print("--- Daily cost around the deployment (Oct 15) and burst (Nov 5-7) ---")
print(con.sql(f"""
    WITH daily AS (
        SELECT CAST("lineItem/UsageStartDate" AS DATE) AS day,
               ROUND(SUM("lineItem/UnblendedCost"), 0) AS cost
        FROM '{path}'
        GROUP BY day
    )
    SELECT * FROM daily
    WHERE day BETWEEN DATE '2026-10-12' AND DATE '2026-10-18'
       OR day BETWEEN DATE '2026-11-03' AND DATE '2026-11-09'
    ORDER BY day
""").df())
