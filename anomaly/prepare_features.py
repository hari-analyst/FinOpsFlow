import duckdb
import pandas as pd
import numpy as np
from pathlib import Path

INPUT_FILE = "data/processed/daily_resource_cost.parquet"
OUTPUT_FILE = "data/processed/anomaly_features.parquet"

print("Loading resource-level daily cost dataset...")

df = pd.read_parquet(INPUT_FILE)

df["charge_date"] = pd.to_datetime(df["charge_date"])
df = df.sort_values(
    ["provider_name", "resource_id", "charge_date"]
).reset_index(drop=True)

print("Input rows:", len(df))
print("Unique resources:", df["resource_id"].nunique())

# Calculate historical baseline using previous observations only.
group = df.groupby(
    ["provider_name", "resource_id"],
    sort=False
)["daily_cost"]

df["baseline_cost"] = group.transform(
    lambda s: s.shift(1).rolling(
        window=7,
        min_periods=3
    ).median()
)

# Calculate features.
df["log_daily_cost"] = np.log1p(df["daily_cost"])

df["log_baseline_cost"] = np.log1p(
    df["baseline_cost"].clip(lower=0)
)

df["cost_ratio"] = (
    df["daily_cost"] / df["baseline_cost"].replace(0, np.nan)
)

df["log_cost_ratio"] = np.log1p(
    df["cost_ratio"].clip(lower=0)
)

# Keep only rows with enough historical observations.
features = df.dropna(
    subset=[
        "baseline_cost",
        "log_daily_cost",
        "log_baseline_cost",
        "cost_ratio",
        "log_cost_ratio"
    ]
).copy()

Path("data/processed").mkdir(parents=True, exist_ok=True)

features.to_parquet(OUTPUT_FILE, index=False)

print("\n--- FEATURE ENGINEERING SUMMARY ---")
print("Input rows:", len(df))
print("Rows with sufficient history:", len(features))
print("Rows excluded due to insufficient history:", len(df) - len(features))
print("Resources:", features["resource_id"].nunique())
print("Output file:", OUTPUT_FILE)

print("\n--- FEATURE COLUMNS ---")
print(
    features[
        [
            "charge_date",
            "provider_name",
            "resource_id",
            "daily_cost",
            "baseline_cost",
            "cost_ratio",
            "log_daily_cost",
            "log_cost_ratio"
        ]
    ].head(10).to_string(index=False)
)

print("\n--- GPU BURST FEATURE CHECK ---")

targets = ["i-c621fbcd16d9"]

gpu_rows = features[
    features["resource_id"].isin(targets)
    & features["charge_date"].between(
        "2026-11-05", "2026-11-07"
    )
]

print(
    gpu_rows[
        [
            "charge_date",
            "provider_name",
            "daily_cost",
            "baseline_cost",
            "cost_ratio",
            "log_cost_ratio"
        ]
    ].to_string(index=False)
)

print("\nFeature dataset created successfully.")
