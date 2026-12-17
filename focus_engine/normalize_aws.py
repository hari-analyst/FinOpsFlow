# =====================================================
# normalize_aws.py
# Converts the raw AWS bill into the FOCUS format.
# Input : data/raw/aws_cur.parquet     (AWS column names)
# Output: data/focus/focus_aws.parquet (FOCUS column names)
# =====================================================

import duckdb                            # the database engine that does the work
from pathlib import Path                 # safe file paths

# ---------- WHERE THE FILES ARE ----------
ROOT = Path(__file__).resolve().parent.parent       # project root folder (FinOpsFlow)
SOURCE = ROOT / "data" / "raw" / "aws_cur.parquet"  # the raw AWS bill
OUT_DIR = ROOT / "data" / "focus"                   # new folder for FOCUS files
OUT_DIR.mkdir(parents=True, exist_ok=True)          # create it if it doesn't exist
OUTPUT = OUT_DIR / "focus_aws.parquet"              # the file we are about to write

# ---------- THE TRANSLATION (one SQL command) ----------
con = duckdb.connect()                              # temporary in-memory database

con.sql(f"""
COPY (
    SELECT
        'AWS'                                         AS ProviderName,
        "bill/PayerAccountId"                         AS BillingAccountId,
        "lineItem/UsageAccountId"                     AS SubAccountId,
        "lineItem/CurrencyCode"                       AS BillingCurrency,

        -- which month's bill: cut the start time down to the 1st of the month
        CAST(date_trunc('month', "lineItem/UsageStartDate") AS TIMESTAMP)
                                                      AS BillingPeriodStart,
        CAST(date_trunc('month', "lineItem/UsageStartDate") + INTERVAL 1 MONTH AS TIMESTAMP)
                                                      AS BillingPeriodEnd,

        CAST("lineItem/UsageStartDate" AS TIMESTAMP)  AS ChargePeriodStart,
        CAST("lineItem/UsageEndDate"   AS TIMESTAMP)  AS ChargePeriodEnd,

        'Usage'                                       AS ChargeCategory,

        -- Committed = covered by a Savings Plan, Standard = normal pay-as-you-go
        CASE WHEN "lineItem/LineItemType" = 'SavingsPlanCoveredUsage'
             THEN 'Committed' ELSE 'Standard' END     AS PricingCategory,

        "product/ProductName"                         AS ServiceName,

        -- group the many AWS products into a few big categories
        CASE "product/ProductName"
            WHEN 'Amazon Elastic Compute Cloud'        THEN 'Compute'
            WHEN 'AWS Lambda'                          THEN 'Compute'
            WHEN 'Amazon Simple Storage Service'       THEN 'Storage'
            WHEN 'Amazon Relational Database Service'  THEN 'Databases'
            WHEN 'Amazon DynamoDB'                     THEN 'Databases'
            ELSE 'Other'
        END                                           AS ServiceCategory,

        "lineItem/ResourceId"                         AS ResourceId,
        "product/region"                              AS RegionId,

        -- the region code written as a readable name
        CASE "product/region"
            WHEN 'ap-south-1' THEN 'Asia Pacific (Mumbai)'
            WHEN 'us-east-1'  THEN 'US East (N. Virginia)'
            WHEN 'eu-west-1'  THEN 'Europe (Ireland)'
            ELSE 'Other'
        END                                           AS RegionName,

        CAST("lineItem/UnblendedCost" AS DOUBLE)      AS BilledCost,

        -- true cost: the Savings Plan price when covered, otherwise the normal price
        CAST(CASE WHEN "lineItem/LineItemType" = 'SavingsPlanCoveredUsage'
                  THEN "savingsPlan/SavingsPlanEffectiveCost"
                  ELSE "lineItem/UnblendedCost" END AS DOUBLE)
                                                      AS EffectiveCost,

        CAST("pricing/publicOnDemandCost" AS DOUBLE)  AS ListCost,
        "resourceTags/user:team"                      AS x_Team
    FROM '{SOURCE}'
) TO '{OUTPUT}' (FORMAT PARQUET, COMPRESSION SNAPPY)
""")

# ---------- QUICK REPORT ----------
rows = con.sql(f"SELECT COUNT(*) FROM '{OUTPUT}'").fetchall()[0][0]
size_mb = OUTPUT.stat().st_size / 1_000_000
print(f"Done! {rows:,} rows, {size_mb:.0f} MB")
print(f"Saved to: {OUTPUT}")