# =====================================================
# normalization_audit.py
# Proves that one AWS EC2 row and one Azure Virtual Machines row,
# which look completely different in the raw bills, end up in the
# identical FOCUS schema. Writes docs/normalization_audit.md.
# =====================================================

import math
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "finopsflow.duckdb"
AWS_RAW = ROOT / "data" / "raw" / "aws_cur.parquet"
AZ_RAW = ROOT / "data" / "raw" / "azure_billing.parquet"
REPORT = ROOT / "docs" / "normalization_audit.md"

FOCUS_COLS = ["ProviderName", "BillingAccountId", "SubAccountId", "BillingCurrency",
              "BillingPeriodStart", "BillingPeriodEnd", "ChargePeriodStart", "ChargePeriodEnd",
              "ChargeCategory", "PricingCategory", "ServiceName", "ServiceCategory",
              "ResourceId", "RegionId", "RegionName", "BilledCost", "EffectiveCost",
              "ListCost", "x_Team"]

# (FOCUS column, rule in words, raw columns it comes from)
AWS_MAP = [
    ("ProviderName", "constant 'AWS'", []),
    ("BillingAccountId", "direct copy", ["bill/PayerAccountId"]),
    ("SubAccountId", "direct copy", ["lineItem/UsageAccountId"]),
    ("BillingCurrency", "direct copy", ["lineItem/CurrencyCode"]),
    ("BillingPeriodStart", "first day of that month", ["lineItem/UsageStartDate"]),
    ("BillingPeriodEnd", "first day of next month", ["lineItem/UsageStartDate"]),
    ("ChargePeriodStart", "direct copy", ["lineItem/UsageStartDate"]),
    ("ChargePeriodEnd", "direct copy", ["lineItem/UsageEndDate"]),
    ("ChargeCategory", "constant 'Usage'", []),
    ("PricingCategory", "SavingsPlanCoveredUsage becomes Committed", ["lineItem/LineItemType"]),
    ("ServiceName", "direct copy", ["product/ProductName"]),
    ("ServiceCategory", "EC2 becomes Compute", ["product/ProductName"]),
    ("ResourceId", "direct copy", ["lineItem/ResourceId"]),
    ("RegionId", "direct copy", ["product/region"]),
    ("RegionName", "code becomes readable name", ["product/region"]),
    ("BilledCost", "direct copy (the invoice)", ["lineItem/UnblendedCost"]),
    ("EffectiveCost", "Savings Plan cost when covered", ["savingsPlan/SavingsPlanEffectiveCost"]),
    ("ListCost", "direct copy (undiscounted)", ["pricing/publicOnDemandCost"]),
    ("x_Team", "direct copy", ["resourceTags/user:team"]),
]

AZURE_MAP = [
    ("ProviderName", "constant 'Azure'", []),
    ("BillingAccountId", "direct copy", ["BillingAccountId"]),
    ("SubAccountId", "subscription becomes sub-account", ["SubscriptionId"]),
    ("BillingCurrency", "direct copy", ["BillingCurrencyCode"]),
    ("BillingPeriodStart", "first day of that month", ["Date"]),
    ("BillingPeriodEnd", "first day of next month", ["Date"]),
    ("ChargePeriodStart", "midnight of that day (Azure has no hour)", ["Date"]),
    ("ChargePeriodEnd", "midnight of the next day", ["Date"]),
    ("ChargeCategory", "constant 'Usage'", []),
    ("PricingCategory", "Reservation becomes Committed", ["PricingModel"]),
    ("ServiceName", "meter category becomes service name", ["MeterCategory"]),
    ("ServiceCategory", "Virtual Machines becomes Compute", ["MeterCategory"]),
    ("ResourceId", "direct copy (long Azure path)", ["ResourceId"]),
    ("RegionId", "direct copy", ["ResourceLocation"]),
    ("RegionName", "code becomes readable name", ["ResourceLocation"]),
    ("BilledCost", "direct copy (0 for reserved usage)", ["CostInBillingCurrency"]),
    ("EffectiveCost", "Quantity x EffectivePrice", ["Quantity", "EffectivePrice"]),
    ("ListCost", "Quantity x PayGPrice", ["Quantity", "PayGPrice"]),
    ("x_Team", "team value read from the JSON tags", ["Tags"]),
]


def fmt(v):
    """Turn any value into readable text."""
    if v is None:
        return "(none)"
    if isinstance(v, float):
        return "(empty)" if math.isnan(v) else f"{v:.6f}"
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    return str(v)


def fmt_raw(col, v):
    """Azure's raw Date has no time, so show it without one."""
    if col == "Date":
        return pd.Timestamp(v).strftime("%Y-%m-%d")
    return fmt(v)


def one_row(df, label):
    if len(df) == 0:
        raise SystemExit(f"Could not find the {label} row. Check that the earlier steps ran.")
    return df.iloc[0].to_dict()


def mapping_rows(mapping, raw, focus):
    rows = []
    for col, rule, raw_cols in mapping:
        raw_txt = ", ".join(f"{c} = {fmt_raw(c, raw[c])}" for c in raw_cols) or "(no raw column)"
        rows.append((col, rule, raw_txt, fmt(focus[col])))
    return rows


con = duckdb.connect(str(DB), read_only=True)

# ---------- PICK ONE AWS EC2 ROW (Savings Plan covered, after the deployment) ----------
aws_raw = one_row(con.sql(f"""
    SELECT * FROM '{AWS_RAW}'
    WHERE "product/ProductName" = 'Amazon Elastic Compute Cloud'
      AND "lineItem/LineItemType" = 'SavingsPlanCoveredUsage'
      AND "lineItem/UsageStartDate" >= TIMESTAMP '2026-10-20'
    ORDER BY "lineItem/UsageStartDate", "lineItem/ResourceId", "lineItem/UsageAmount"
    LIMIT 1
""").df(), "AWS EC2")

a_start = pd.Timestamp(aws_raw["lineItem/UsageStartDate"]).strftime("%Y-%m-%d %H:%M:%S")
a_cost = float(aws_raw["lineItem/UnblendedCost"])
aws_focus = one_row(con.sql(f"""
    SELECT * FROM focus_costs
    WHERE ProviderName = 'AWS'
      AND ResourceId = '{aws_raw["lineItem/ResourceId"]}'
      AND ChargePeriodStart = TIMESTAMP '{a_start}'
      AND abs(BilledCost - {a_cost!r}) < 0.000001
    LIMIT 1
""").df(), "matching AWS FOCUS")

# ---------- PICK ONE AZURE VM ROW (Reservation covered, after the deployment) ----------
az_raw = one_row(con.sql(f"""
    SELECT * FROM '{AZ_RAW}'
    WHERE "MeterCategory" = 'Virtual Machines'
      AND "PricingModel" = 'Reservation'
      AND "Date" >= DATE '2026-10-20'
    ORDER BY "Date", "ResourceId", "Quantity"
    LIMIT 1
""").df(), "Azure VM")

z_day = pd.Timestamp(az_raw["Date"]).strftime("%Y-%m-%d")
z_eff = float(az_raw["Quantity"]) * float(az_raw["EffectivePrice"])
az_focus = one_row(con.sql(f"""
    SELECT * FROM focus_costs
    WHERE ProviderName = 'Azure'
      AND ResourceId = '{az_raw["ResourceId"]}'
      AND ChargePeriodStart = TIMESTAMP '{z_day} 00:00:00'
      AND abs(EffectiveCost - {z_eff!r}) < 0.000001
    LIMIT 1
""").df(), "matching Azure FOCUS")
con.close()

aws_rows = mapping_rows(AWS_MAP, aws_raw, aws_focus)
az_rows = mapping_rows(AZURE_MAP, az_raw, az_focus)
same_schema = list(aws_focus.keys()) == list(az_focus.keys()) == FOCUS_COLS

# ---------- PRINT TO THE TERMINAL ----------
for title, rows in (("AWS EC2 row: raw to FOCUS", aws_rows), ("Azure VM row: raw to FOCUS", az_rows)):
    print(f"\n=== {title} ===")
    for col, rule, raw_txt, val in rows:
        print(f"{col}\n    raw      : {raw_txt}\n    rule     : {rule}\n    FOCUS    : {val}")

print("\n=== The two FOCUS rows side by side ===")
print(f"{'FOCUS column':<20} {'AWS EC2 row':<38} Azure VM row")
for c in FOCUS_COLS:
    print(f"{c:<20} {fmt(aws_focus[c])[:36]:<38} {fmt(az_focus[c])[:60]}")

verdict = (f"IDENTICAL: both rows have the same {len(FOCUS_COLS)} FOCUS columns, same names, same order."
           if same_schema else "DIFFERENT: the two rows do not share the same columns. Check the normalization scripts.")
print(f"\n=== SCHEMA VERDICT ===\n{verdict}")

print("\n=== Billed vs effective cost ===")
print(f"AWS EC2   billed {aws_focus['BilledCost']:.4f}  effective {aws_focus['EffectiveCost']:.4f}  "
      f"list {aws_focus['ListCost']:.4f}  (Savings Plan: effective is lower than billed)")
print(f"Azure VM  billed {az_focus['BilledCost']:.4f}  effective {az_focus['EffectiveCost']:.4f}  "
      f"list {az_focus['ListCost']:.4f}  (Reservation: invoice shows 0, true cost is above 0)")

# ---------- WRITE THE REPORT ----------
md = ["# Normalization Audit: AWS EC2 vs Azure Virtual Machines", "",
      f"Generated: {date.today()} by benchmark/normalization_audit.py  ",
      "Source tables: data/raw/aws_cur.parquet, data/raw/azure_billing.parquet, focus_costs (DuckDB)", "",
      "## Goal",
      "Prove that an AWS EC2 cost and an Azure VM cost map to the identical FOCUS schema.", "",
      "## Rows chosen",
      f"- AWS: EC2 resource `{aws_raw['lineItem/ResourceId']}`, Savings Plan covered usage on {a_start}.",
      f"- Azure: Virtual Machines resource `{az_raw['ResourceId']}`, Reservation covered usage on {z_day}.", "",
      "## Step 1: AWS EC2 row, raw to FOCUS", "",
      "| FOCUS column | Raw source and value | Rule | FOCUS value |", "|---|---|---|---|"]
md += [f"| {c} | {r} | {rule} | {v} |" for c, rule, r, v in aws_rows]
md += ["", "## Step 2: Azure VM row, raw to FOCUS", "",
       "| FOCUS column | Raw source and value | Rule | FOCUS value |", "|---|---|---|---|"]
md += [f"| {c} | {r} | {rule} | {v} |" for c, rule, r, v in az_rows]
md += ["", "## Step 3: The two FOCUS rows side by side", "",
       "| FOCUS column | AWS EC2 | Azure VM |", "|---|---|---|"]
md += [f"| {c} | {fmt(aws_focus[c])} | {fmt(az_focus[c])} |" for c in FOCUS_COLS]
md += ["", "## Result", f"**{verdict}**", "",
       "## What the cost columns show",
       f"- AWS EC2 (Savings Plan): BilledCost {aws_focus['BilledCost']:.4f}, "
       f"EffectiveCost {aws_focus['EffectiveCost']:.4f}, ListCost {aws_focus['ListCost']:.4f}. "
       "The effective cost is lower than the invoice because of the commitment discount.",
       f"- Azure VM (Reservation): BilledCost {az_focus['BilledCost']:.4f}, "
       f"EffectiveCost {az_focus['EffectiveCost']:.4f}, ListCost {az_focus['ListCost']:.4f}. "
       "The invoice shows 0 because the reservation was prepaid, but the usage has a real cost.",
       "- FOCUS keeps both BilledCost and EffectiveCost, so the two different discount models can be compared fairly.", ""]
REPORT.write_text("\n".join(md))
print(f"\nReport written to: {REPORT}")