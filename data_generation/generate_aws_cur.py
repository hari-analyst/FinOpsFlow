# ---------- IMPORTS ----------
import numpy as np                      # fast math and random numbers
import pandas as pd                     # tables (DataFrames) and dates
import pyarrow as pa                    # converts pandas tables to Parquet-ready format
import pyarrow.parquet as pq            # writes Parquet files
from pathlib import Path                # handles file paths safely

# ---------- SETTINGS ----------
SEED = 42                                # same seed = same data every run
START_DATE = pd.Timestamp("2026-09-01")  # first day of billing data
NUM_DAYS = 90                            # Sep 1 to Nov 29
ROWS_PER_DAY = 55_000                    # 90 x 55,000 = about 4.95 million rows
DEPLOY_DATE = pd.Timestamp("2026-10-15") # the bad deployment
DEPLOY_MULTIPLIER = 1.40                 # EC2 cost is 40% higher afterwards
BURST_START = pd.Timestamp("2026-11-05") # burst begins
BURST_END = pd.Timestamp("2026-11-07")   # burst ends
BURST_ROWS = 3_000                       # extra rows per burst day on one resource

ACCOUNTS = ["111122223333", "444455556666", "777788889999", "101010101010"]
ACCOUNT_PROBS = [0.45, 0.25, 0.20, 0.10]
REGIONS = ["ap-south-1", "us-east-1", "eu-west-1"]
REGION_PROBS = [0.5, 0.3, 0.2]
TEAMS = ["Search", "Payments", "Recommendations", "Platform"]

EC2 = "Amazon Elastic Compute Cloud"

SERVICES = {
    EC2: {"count": 800, "price": (0.05, 1.2),
          "usage_types": ["BoxUsage:t3.medium", "BoxUsage:m5.large", "BoxUsage:c5.xlarge", "BoxUsage:r5.large"],
          "prefix": "i-"},
    "Amazon Simple Storage Service": {"count": 400, "price": (0.002, 0.05),
          "usage_types": ["TimedStorage-ByteHrs", "Requests-Tier1"], "prefix": "bucket-"},
    "Amazon Relational Database Service": {"count": 300, "price": (0.1, 1.5),
          "usage_types": ["InstanceUsage:db.r5.large", "InstanceUsage:db.m5.large"], "prefix": "db-"},
    "AWS Lambda": {"count": 300, "price": (0.0005, 0.02),
          "usage_types": ["Lambda-GB-Second", "Request"], "prefix": "fn-"},
    "Amazon DynamoDB": {"count": 200, "price": (0.01, 0.3),
          "usage_types": ["ReadCapacityUnit-Hrs", "WriteCapacityUnit-Hrs"], "prefix": "tbl-"},
}

# ---------- OUTPUT LOCATION ----------
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_FILE = OUTPUT_DIR / "aws_cur.parquet"

# ---------- STEP A: catalog of fake resources ----------
rng = np.random.default_rng(SEED)
catalog_rows = []
for service, cfg in SERVICES.items():
    for _ in range(cfg["count"]):
        suffix = f"{int(rng.integers(0, 16**12)):012x}"
        catalog_rows.append({
            "resource_id": cfg["prefix"] + suffix,
            "service": service,
            "usage_type": str(rng.choice(cfg["usage_types"])),
            "unit_price": float(rng.uniform(*cfg["price"])),
            "account": str(rng.choice(ACCOUNTS, p=ACCOUNT_PROBS)),
            "region": str(rng.choice(REGIONS, p=REGION_PROBS)),
            "team": str(rng.choice(TEAMS)),
        })
catalog = pd.DataFrame(catalog_rows)

# One special expensive EC2 machine that causes the Nov 5-7 burst
burst_idx = int(catalog.index[catalog["service"] == EC2][0])
catalog.loc[burst_idx, "usage_type"] = "BoxUsage:p3.8xlarge"
catalog.loc[burst_idx, "unit_price"] = 3.5

res_id = catalog["resource_id"].to_numpy()
service = catalog["service"].to_numpy()
usage_type = catalog["usage_type"].to_numpy()
unit_price = catalog["unit_price"].to_numpy()
account = catalog["account"].to_numpy()
region = catalog["region"].to_numpy()
team = catalog["team"].to_numpy()
is_ec2 = (catalog["service"] == EC2).to_numpy()

weights = rng.lognormal(0, 1, len(catalog))
weights = weights / weights.sum()

# ---------- STEP B: generate one day at a time ----------
writer = None
total_rows = 0
total_cost = 0.0

for d in range(NUM_DAYS):
    day = START_DATE + pd.Timedelta(days=d)

    idx = rng.choice(len(catalog), size=ROWS_PER_DAY, p=weights)
    if BURST_START <= day <= BURST_END:
        idx[:BURST_ROWS] = burst_idx

    hours = rng.integers(0, 24, size=ROWS_PER_DAY)
    usage_start = day + pd.to_timedelta(hours, unit="h")
    usage_end = usage_start + pd.Timedelta(hours=1)

    weekend = 0.85 if day.dayofweek >= 5 else 1.0
    usage_amount = (rng.uniform(0.2, 1.0, ROWS_PER_DAY) * weekend).round(4)

    if day >= DEPLOY_DATE:
        mult = np.where(is_ec2[idx], DEPLOY_MULTIPLIER, 1.0)
    else:
        mult = np.ones(ROWS_PER_DAY)

    on_demand = (usage_amount * unit_price[idx] * mult).round(6)

    is_sp = rng.random(ROWS_PER_DAY) < 0.20
    line_type = np.where(is_sp, "SavingsPlanCoveredUsage", "Usage")
    sp_effective = np.where(is_sp, (on_demand * 0.72).round(6), np.nan)

    df = pd.DataFrame({
        "bill/PayerAccountId": "111122223333",
        "lineItem/UsageAccountId": account[idx],
        "lineItem/LineItemType": line_type,
        "lineItem/UsageStartDate": usage_start.to_numpy(),
        "lineItem/UsageEndDate": usage_end.to_numpy(),
        "product/ProductName": service[idx],
        "product/region": region[idx],
        "lineItem/ResourceId": res_id[idx],
        "lineItem/UsageType": usage_type[idx],
        "lineItem/UsageAmount": usage_amount,
        "lineItem/CurrencyCode": "USD",
        "lineItem/UnblendedCost": on_demand,
        "lineItem/BlendedCost": (on_demand * 0.98).round(6),
        "pricing/publicOnDemandCost": on_demand,
        "savingsPlan/SavingsPlanEffectiveCost": sp_effective,
        "resourceTags/user:team": team[idx],
    })

    table = pa.Table.from_pandas(df, preserve_index=False)
    if writer is None:
        writer = pq.ParquetWriter(OUTPUT_FILE, table.schema, compression="snappy")
    writer.write_table(table)

    total_rows += len(df)
    total_cost += float(on_demand.sum())
    if (d + 1) % 10 == 0:
        print(f"Day {d + 1}/{NUM_DAYS} done ({day.date()})")

writer.close()
size_mb = OUTPUT_FILE.stat().st_size / 1_000_000
print(f"\nDone! {total_rows:,} rows, {size_mb:.0f} MB, total on-demand cost ${total_cost:,.0f}")
print(f"Saved to: {OUTPUT_FILE}")