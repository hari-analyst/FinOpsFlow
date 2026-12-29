
import pandas as pd

INPUT_FILE = "data/processed/daily_resource_cost.parquet"
OUTPUT_FILE = "data/processed/sustained_shift_results.parquet"

INCREASE_THRESHOLD = 1.25
REFERENCE_DAYS = 7
CURRENT_DAYS = 3

df = pd.read_parquet(INPUT_FILE)
df["charge_date"] = pd.to_datetime(df["charge_date"])

services = {
    "AWS": "Amazon Elastic Compute Cloud",
    "Azure": "Virtual Machines"
}

all_results = []

for provider, service in services.items():

    data = df[
        (df["provider_name"] == provider)
        & (df["service_name"] == service)
    ].copy()

    daily = (
        data.groupby("charge_date")["daily_cost"]
        .sum()
        .sort_index()
        .to_frame()
    )

    # Current window: today and previous 2 days
    daily["current_cost"] = (
        daily["daily_cost"]
        .rolling(CURRENT_DAYS)
        .median()
    )

    # Reference window: 7 days before current window
    daily["reference_cost"] = (
        daily["daily_cost"]
        .rolling(REFERENCE_DAYS)
        .median()
        .shift(CURRENT_DAYS)
    )

    daily["cost_ratio"] = (
        daily["current_cost"] / daily["reference_cost"]
    )

    daily["change_pct"] = (
        (daily["cost_ratio"] - 1) * 100
    )

    daily["sustained_shift"] = (
        daily["cost_ratio"] >= INCREASE_THRESHOLD
    )

    daily["provider"] = provider

    all_results.append(daily.reset_index())

results = pd.concat(all_results, ignore_index=True)

print("\n--- TWO-WINDOW SUSTAINED SHIFT RESULTS ---")

for provider in services:

    data = results[
        results["provider"] == provider
    ].copy()

    print(f"\n--- {provider} ---")

    sample = data[
        data["charge_date"].between(
            "2026-10-10", "2026-10-25"
        )
    ][
        [
            "charge_date",
            "daily_cost",
            "reference_cost",
            "current_cost",
            "change_pct",
            "sustained_shift"
        ]
    ]

    sample = sample.copy()
    numeric_cols = sample.select_dtypes(include="number").columns
    sample[numeric_cols] = sample[numeric_cols].round(2)

    print(sample.to_string(index=False))

    alerts = data[data["sustained_shift"]]

    print("\nShift alert days:", len(alerts))

    if not alerts.empty:
        print(
            "First detected date:",
            alerts["charge_date"].min().date()
        )
    else:
        print("No sustained shifts detected.")
