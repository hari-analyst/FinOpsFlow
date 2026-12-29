import pandas as pd

FILE = "data/processed/anomaly_results.parquet"

df = pd.read_parquet(FILE)

print("--- ANOMALIES BY DATE ---")
print(
    df[df["is_anomaly"]]
    .groupby("charge_date")
    .size()
    .sort_values(ascending=False)
    .head(15)
    .to_string()
)

print("\n--- ANOMALIES BY COST RATIO ---")

anomalies = df[df["is_anomaly"]].copy()

anomalies["ratio_group"] = pd.cut(
    anomalies["cost_ratio"],
    bins=[0, 0.5, 0.8, 1.0, 1.2, 2.0, float("inf")],
    labels=[
        "Below 0.5x",
        "0.5x to 0.8x",
        "0.8x to 1.0x",
        "1.0x to 1.2x",
        "1.2x to 2.0x",
        "Above 2.0x"
    ]
)

print(
    anomalies["ratio_group"]
    .value_counts(sort=False)
    .to_string()
)

print("\n--- ANOMALIES BY SERVICE ---")
print(
    anomalies.groupby(
        ["provider_name", "service_name"]
    ).size()
    .sort_values(ascending=False)
    .head(15)
    .to_string()
)

print("\n--- RESOURCES WITH MOST ANOMALY DAYS ---")
print(
    anomalies.groupby(
        ["provider_name", "resource_id"]
    ).agg(
        anomaly_days=("charge_date", "count"),
        average_ratio=("cost_ratio", "mean"),
        maximum_ratio=("cost_ratio", "max"),
        maximum_cost=("daily_cost", "max")
    )
    .sort_values("anomaly_days", ascending=False)
    .head(15)
    .to_string()
)

print("\n--- COST INCREASE VS DECREASE ---")
print("Anomalies above baseline:", int((anomalies["cost_ratio"] > 1).sum()))
print("Anomalies below baseline:", int((anomalies["cost_ratio"] < 1).sum()))

print("\nValidation checks completed.")
