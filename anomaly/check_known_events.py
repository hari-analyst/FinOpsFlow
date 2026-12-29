import pandas as pd

df = pd.read_parquet(
    "data/processed/anomaly_results.parquet"
)

# Examine the October 15 deployment event.
print("--- OCTOBER DEPLOYMENT EVENT ---")

oct_event = df[
    (df["charge_date"] >= "2026-10-12")
    & (df["charge_date"] <= "2026-10-21")
    & (df["service_name"].isin([
        "Amazon Elastic Compute Cloud",
        "Virtual Machines"
    ]))
]

print(
    oct_event.groupby(
        ["charge_date", "provider_name"]
    ).agg(
        resources=("resource_id", "nunique"),
        records=("resource_id", "size"),
        anomalies=("is_anomaly", "sum"),
        anomaly_rate=("is_anomaly", "mean"),
        avg_cost_ratio=("cost_ratio", "mean")
    ).round(3).to_string()
)

# Examine the resources repeatedly flagged by the model.
print("\n--- REPEATEDLY FLAGGED RESOURCE CHECK ---")

repeated = (
    df[df["is_anomaly"]]
    .groupby(["provider_name", "resource_id"])
    .agg(
        anomaly_days=("charge_date", "count"),
        avg_ratio=("cost_ratio", "mean"),
        min_ratio=("cost_ratio", "min"),
        max_ratio=("cost_ratio", "max")
    )
    .sort_values("anomaly_days", ascending=False)
    .head(5)
)

print(repeated.to_string())

print("\n--- GPU EVENT SUMMARY ---")

gpu = df[
    (df["charge_date"] >= "2026-11-05")
    & (df["charge_date"] <= "2026-11-07")
    & (df["daily_cost"] > 1000)
]

print(
    gpu.groupby("provider_name").agg(
        records=("resource_id", "size"),
        detected=("is_anomaly", "sum")
    ).to_string()
)

print("\nKnown-event diagnostic completed.")
