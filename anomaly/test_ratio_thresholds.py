import pandas as pd

df = pd.read_parquet(
    "data/processed/anomaly_results.parquet"
)

thresholds = [1.25, 1.35, 1.50, 2.00]

print("--- OVERALL RESOURCE-RELATIVE THRESHOLD TEST ---")

for threshold in thresholds:
    flagged = df[df["cost_ratio"] >= threshold]

    print(
        f"\nThreshold: {threshold}x"
        f"\nFlagged records: {len(flagged)}"
        f"\nPercentage: {len(flagged) / len(df) * 100:.3f}%"
    )

print("\n--- OCTOBER DEPLOYMENT EVENT ---")

october = df[
    df["charge_date"].between(
        "2026-10-12", "2026-10-21"
    )
]

for threshold in thresholds:
    print(f"\nThreshold: {threshold}x")

    result = (
        october[october["cost_ratio"] >= threshold]
        .groupby(["charge_date", "provider_name"])
        .agg(
            flagged_resources=("resource_id", "nunique"),
            total_resources=("resource_id", "nunique")
        )
    )

    # Calculate against all resources for each date/provider.
    totals = (
        october.groupby(["charge_date", "provider_name"])
        ["resource_id"].nunique()
    )

    result["total_resources"] = totals
    result["detection_rate"] = (
        result["flagged_resources"] / result["total_resources"] * 100
    )

    print(result.round(2).to_string())

print("\n--- GPU BURST CHECK ---")

gpu = df[
    df["charge_date"].between(
        "2026-11-05", "2026-11-07"
    )
    & (df["daily_cost"] > 1000)
]

for threshold in thresholds:
    detected = gpu[gpu["cost_ratio"] >= threshold]

    print(
        f"Threshold {threshold}x: "
        f"{len(detected)} of {len(gpu)} GPU burst records detected"
    )

print("\nThreshold comparison completed.")
