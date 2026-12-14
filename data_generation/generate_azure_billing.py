# =====================================================
# generate_azure_billing.py
# Creates a fake Azure billing file (~4.95 million rows)
# using native Azure column names.
# =====================================================

# ---------- IMPORTS ----------
import json                              # turns a Python dict into JSON text (for the Tags column)
import numpy as np                       # fast math and random numbers
import pandas as pd                      # tables (DataFrames) and dates
import pyarrow as pa                     # converts pandas tables to Parquet-ready format
import pyarrow.parquet as pq             # writes Parquet files
from pathlib import Path                 # handles file paths safely

# ---------- SETTINGS (change these to change the dataset) ----------
SEED = 7                                  # fixed seed: same data on every run (different from AWS's 42)
START_DATE = pd.Timestamp("2026-09-01")   # first day, same as AWS so the two bills line up
NUM_DAYS = 90                             # Sep 1 to Nov 29
ROWS_PER_DAY = 55_000                     # 90 x 55,000 = 4.95 million rows
DEPLOY_DATE = pd.Timestamp("2026-10-15")  # the bad deployment, same day as AWS
DEPLOY_MULTIPLIER = 1.40                  # Virtual Machine costs are 40% higher afterwards
BURST_START = pd.Timestamp("2026-11-05")  # cost burst begins
BURST_END = pd.Timestamp("2026-11-07")    # cost burst ends
BURST_ROWS = 3_000                        # extra rows per burst day on one expensive VM

SUBSCRIPTIONS = ["aaaa1111-0000-4000-8000-000000000001",
                 "bbbb2222-0000-4000-8000-000000000002",
                 "cccc3333-0000-4000-8000-000000000003"]   # fake Azure subscription IDs
SUB_PROBS = [0.5, 0.3, 0.2]               # share of resources per subscription (sums to 1)
LOCATIONS = ["centralindia", "eastus", "westeurope"]       # Azure's region naming style
LOC_PROBS = [0.5, 0.3, 0.2]               # share of resources per region
TEAMS = ["Search", "Payments", "Recommendations", "Platform"]   # same teams as AWS

VM = "Virtual Machines"                   # Azure's equivalent of AWS EC2

# For each Azure service: how many resources, price range per unit, meter names, name prefix
SERVICES = {
    VM: {"count": 700, "price": (0.05, 1.3),
         "meters": ["D2s v3", "D4s v3", "E2s v3", "F4s v2"], "prefix": "vm-"},
    "Storage": {"count": 400, "price": (0.002, 0.05),
         "meters": ["Hot LRS Data Stored", "Hot Read Operations"], "prefix": "st"},
    "Azure SQL Database": {"count": 300, "price": (0.1, 1.5),
         "meters": ["Gen5 vCore", "Standard S3 DTU"], "prefix": "sql-"},
    "Functions": {"count": 300, "price": (0.0005, 0.02),
         "meters": ["Execution Time", "Total Executions"], "prefix": "func-"},
    "Azure Cosmos DB": {"count": 200, "price": (0.01, 0.3),
         "meters": ["RUs per Second", "Data Stored"], "prefix": "cosmos-"},
}

# ---------- OUTPUT LOCATION ----------
# __file__ = this script. .parent.parent = project root. So the file always lands in data/raw/.
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)           # create the folder if missing
OUTPUT_FILE = OUTPUT_DIR / "azure_billing.parquet"      # final file path

# ---------- STEP A: build a catalog of fake Azure resources ----------
rng = np.random.default_rng(SEED)        # the random number generator (seeded = repeatable)
catalog_rows = []                        # one dictionary per resource goes in here
for service, cfg in SERVICES.items():    # loop over each Azure service
    for _ in range(cfg["count"]):        # create as many resources as configured
        suffix = f"{int(rng.integers(0, 16**10)):010x}"          # random 10-character hex string
        sub = str(rng.choice(SUBSCRIPTIONS, p=SUB_PROBS))        # pick a subscription
        name = cfg["prefix"] + suffix                            # e.g. vm-3fa91c0b22
        catalog_rows.append({
            # Azure resource IDs are long paths, unlike AWS IDs
            "resource_id": f"/subscriptions/{sub}/resourceGroups/rg-{suffix[:4]}/providers/{service.replace(' ', '')}/{name}",
            "service": service,
            "meter": str(rng.choice(cfg["meters"])),             # what is being measured
            "unit_price": float(rng.uniform(*cfg["price"])),     # price per unit (hour)
            "subscription": sub,
            "location": str(rng.choice(LOCATIONS, p=LOC_PROBS)),
            "tags": json.dumps({"team": str(rng.choice(TEAMS))}),  # Azure stores tags as JSON text
        })
catalog = pd.DataFrame(catalog_rows)     # turn the list into a table of 1,900 resources

# Make ONE special expensive VM that causes the Nov 5-7 burst
burst_idx = int(catalog.index[catalog["service"] == VM][0])     # row number of the first VM
catalog.loc[burst_idx, "meter"] = "NC24 GPU"                    # a big GPU machine
catalog.loc[burst_idx, "unit_price"] = 3.5                      # expensive per hour

# Pull columns into numpy arrays (much faster inside the big loop)
res_id = catalog["resource_id"].to_numpy()
service = catalog["service"].to_numpy()
meter = catalog["meter"].to_numpy()
unit_price = catalog["unit_price"].to_numpy()
subscription = catalog["subscription"].to_numpy()
location = catalog["location"].to_numpy()
tags = catalog["tags"].to_numpy()
is_vm = (catalog["service"] == VM).to_numpy()          # True/False per resource: is it a VM?

# Popularity: some resources are used far more than others (realistic)
weights = rng.lognormal(0, 1, len(catalog))
weights = weights / weights.sum()                      # must sum to 1 to be used as probabilities

# ---------- STEP B: generate the data one day at a time ----------
writer = None                            # Parquet writer, created after the first day
total_rows = 0                           # running count of rows written
total_cost = 0.0                         # running total of effective cost

for d in range(NUM_DAYS):                                   # d = 0, 1, 2 ... 89
    day = START_DATE + pd.Timedelta(days=d)                 # the actual date for this loop

    # choose which resource each of today's rows belongs to
    idx = rng.choice(len(catalog), size=ROWS_PER_DAY, p=weights)
    if BURST_START <= day <= BURST_END:                     # on burst days...
        idx[:BURST_ROWS] = burst_idx                        # ...force 3,000 rows to the GPU VM

    weekend = 0.85 if day.dayofweek >= 5 else 1.0           # Sat/Sun: 15% less usage
    quantity = (rng.uniform(0.2, 1.0, ROWS_PER_DAY) * weekend).round(4)   # hours used

    if day >= DEPLOY_DATE:                                  # after the bad deployment...
        mult = np.where(is_vm[idx], DEPLOY_MULTIPLIER, 1.0) # ...VM rows cost 1.4x, others 1.0x
    else:
        mult = np.ones(ROWS_PER_DAY)                        # before: no change

    pay_g_price = (unit_price[idx] * mult).round(6)         # pay-as-you-go (list) price per unit
    list_cost = quantity * pay_g_price                      # cost at list price

    # 25% of rows are covered by a Reservation (prepaid commitment, ~30% cheaper)
    is_res = rng.random(ROWS_PER_DAY) < 0.25
    effective_price = np.where(is_res, pay_g_price * 0.70, pay_g_price).round(6)  # real price per unit
    pricing_model = np.where(is_res, "Reservation", "OnDemand")

    # Reserved usage was paid up front, so the invoice line shows 0. Other rows are billed at list.
    cost_billing = np.where(is_res, 0.0, list_cost).round(6)

    df = pd.DataFrame({
        "BillingAccountId": "AZ-BILL-0001",                 # one billing account for everything
        "SubscriptionId": subscription[idx],                # Azure's word for account
        "Date": day.date(),                                 # a plain date; Azure has no hour here
        "MeterCategory": service[idx],                      # Azure's word for service
        "MeterName": meter[idx],                            # what is measured
        "ResourceId": res_id[idx],                          # long Azure path
        "ResourceLocation": location[idx],                  # Azure region name
        "Quantity": quantity,                               # units used
        "UnitOfMeasure": "1 Hour",
        "BillingCurrencyCode": "USD",
        "CostInBillingCurrency": cost_billing,              # invoiced cost -> FOCUS BilledCost
        "PayGPrice": pay_g_price,                           # list price -> used for FOCUS ListCost
        "EffectivePrice": effective_price,                  # real price -> used for FOCUS EffectiveCost
        "PricingModel": pricing_model,                      # OnDemand or Reservation
        "Tags": tags[idx],                                  # JSON text, e.g. {"team": "Search"}
    })

    table = pa.Table.from_pandas(df, preserve_index=False)  # pandas -> Arrow
    if writer is None:                                      # first day only: open the file
        writer = pq.ParquetWriter(OUTPUT_FILE, table.schema, compression="snappy")
    writer.write_table(table)                               # append today's rows

    total_rows += len(df)
    total_cost += float((quantity * effective_price).sum())
    if (d + 1) % 10 == 0:                                   # progress message every 10 days
        print(f"Day {d + 1}/{NUM_DAYS} done ({day.date()})")

writer.close()                                              # finish the file (very important!)
size_mb = OUTPUT_FILE.stat().st_size / 1_000_000
print(f"\nDone! {total_rows:,} rows, {size_mb:.0f} MB, total effective cost ${total_cost:,.0f}")
print(f"Saved to: {OUTPUT_FILE}")