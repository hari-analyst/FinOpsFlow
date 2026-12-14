import duckdb                                    # our database engine

con = duckdb.connect()                           # temporary in-memory database
path = "data/raw/azure_billing.parquet"          # file we just generated

print("--- 1. Total rows ---")
print(con.sql(f"SELECT COUNT(*) AS total_rows FROM '{path}'").df())

print("--- 2. Column names and types ---")
print(con.sql(f"DESCRIBE SELECT * FROM '{path}'").df()[["column_name", "column_type"]])

print("--- 3. Daily effective cost around Oct 15 (deployment) and Nov 5-7 (burst) ---")
print(con.sql(f"""
    WITH daily AS (                                                     -- named temporary result
        SELECT "Date" AS day,
               ROUND(SUM("Quantity" * "EffectivePrice"), 0) AS effective_cost   -- true cost per day
        FROM '{path}'
        GROUP BY day
    )
    SELECT * FROM daily
    WHERE day BETWEEN DATE '2026-10-12' AND DATE '2026-10-18'
       OR day BETWEEN DATE '2026-11-03' AND DATE '2026-11-09'
    ORDER BY day
""").df())

print("--- 4. Billed vs effective cost by pricing model ---")
print(con.sql(f"""
    SELECT "PricingModel",
           ROUND(SUM("CostInBillingCurrency"), 0) AS billed_cost,
           ROUND(SUM("Quantity" * "EffectivePrice"), 0) AS effective_cost
    FROM '{path}'
    GROUP BY "PricingModel"
""").df())