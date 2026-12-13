import duckdb                                   # our database engine

con = duckdb.connect()                          # temporary in-memory database
path = "data/raw/aws_cur.parquet"               # the file we generated

# 1) row count
print(con.sql(f"SELECT COUNT(*) AS total_rows FROM '{path}'").df())

# 2) daily cost around the two planted events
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