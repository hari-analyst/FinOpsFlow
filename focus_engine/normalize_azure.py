# =====================================================
# normalize_azure.py
# Converts the raw Azure bill into the FOCUS format.
# Input : data/raw/azure_billing.parquet  (Azure column names)
# Output: data/focus/focus_azure.parquet  (same 19 FOCUS columns as AWS)
# =====================================================

import duckdb
from pathlib import Path

# ---------- WHERE THE FILES ARE ----------
ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data" / "raw" / "azure_billing.parquet"
OUT_DIR = ROOT / "data" / "focus"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT = OUT_DIR / "focus_azure.parquet"

con = duckdb.connect()

con.sql(f"""
COPY (
    SELECT
        'Azure'                                       AS ProviderName,
        "BillingAccountId"                            AS BillingAccountId,
        "SubscriptionId"                              AS SubAccountId,
        "BillingCurrencyCode"                         AS BillingCurrency,

        -- billing month: 1st of this month, and 1st of next month
        CAST(date_trunc('month', "Date") AS TIMESTAMP)
                                                      AS BillingPeriodStart,
        CAST(date_trunc('month', "Date") + INTERVAL 1 MONTH AS TIMESTAMP)
                                                      AS BillingPeriodEnd,

        -- Azure has only a date, so the charge covers midnight to the next midnight
        CAST("Date" AS TIMESTAMP)                     AS ChargePeriodStart,
        CAST(CAST("Date" AS TIMESTAMP) + INTERVAL 1 DAY AS TIMESTAMP)
                                                      AS ChargePeriodEnd,

        'Usage'                                       AS ChargeCategory,

        -- Reservation = prepaid commitment, so it is Committed
        CASE WHEN "PricingModel" = 'Reservation'
             THEN 'Committed' ELSE 'Standard' END     AS PricingCategory,

        "MeterCategory"                               AS ServiceName,

        CASE "MeterCategory"
            WHEN 'Virtual Machines'    THEN 'Compute'
            WHEN 'Functions'           THEN 'Compute'
            WHEN 'Storage'             THEN 'Storage'
            WHEN 'Azure SQL Database'  THEN 'Databases'
            WHEN 'Azure Cosmos DB'     THEN 'Databases'
            ELSE 'Other'
        END                                           AS ServiceCategory,

        "ResourceId"                                  AS ResourceId,
        "ResourceLocation"                            AS RegionId,

        CASE "ResourceLocation"
            WHEN 'centralindia' THEN 'Central India'
            WHEN 'eastus'       THEN 'East US'
            WHEN 'westeurope'   THEN 'West Europe'
            ELSE 'Other'
        END                                           AS RegionName,

        -- what the invoice says (0 for reserved usage)
        CAST("CostInBillingCurrency" AS DOUBLE)       AS BilledCost,

        -- the true cost: units used x the real price per unit
        CAST("Quantity" * "EffectivePrice" AS DOUBLE) AS EffectiveCost,

        -- the undiscounted price: units used x pay-as-you-go price
        CAST("Quantity" * "PayGPrice" AS DOUBLE)      AS ListCost,

        -- the team is hidden inside the JSON text, e.g. {{"team": "Search"}}
        json_extract_string("Tags", '$.team')         AS x_Team
    FROM '{SOURCE}'
) TO '{OUTPUT}' (FORMAT PARQUET, COMPRESSION SNAPPY)
""")

rows = con.sql(f"SELECT COUNT(*) FROM '{OUTPUT}'").fetchall()[0][0]
size_mb = OUTPUT.stat().st_size / 1_000_000
print(f"Done! {rows:,} rows, {size_mb:.0f} MB")
print(f"Saved to: {OUTPUT}")
