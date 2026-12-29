import pandas as pd
from pathlib import Path
from sklearn.ensemble import IsolationForest

INPUT_FILE = "data/processed/anomaly_features.parquet"
OUTPUT_FILE = "data/processed/anomaly_results.parquet"

FEATURE_COLUMNS = [
    "log_daily_cost",
    "log_baseline_cost",
    "log_cost_ratio"
]

print("Loading engineered features...")
df = pd.read_parquet(INPUT_FILE)

X = df[FEATURE_COLUMNS]

print("Rows for model:", len(X))
print("Features:", FEATURE_COLUMNS)

print("\nTraining Isolation Forest...")

model = IsolationForest(
    n_estimators=200,
    contamination=0.005,
    random_state=42,
    n_jobs=-1
)

model.fit(X)

# Isolation Forest returns -1 for anomalies and 1 for normal records.
df["anomaly_prediction"] = model.predict(X)

# Higher anomaly scores indicate more unusual observations.
df["anomaly_score"] = -model.score_samples(X)

df["is_anomaly"] = df["anomaly_prediction"] == -1

Path("data/processed").mkdir(parents=True, exist_ok=True)
df.to_parquet(OUTPUT_FILE, index=False)

print("\n--- MODEL SUMMARY ---")
print("Total records:", len(df))
print("Anomalies detected:", int(df["is_anomaly"].sum()))
print("Normal records:", int((~df["is_anomaly"]).sum()))
print("Anomaly percentage:", round(df["is_anomaly"].mean() * 100, 3), "%")
print("Output file:", OUTPUT_FILE)

print("\n--- ANOMALIES BY PROVIDER ---")
print(
    df[df["is_anomaly"]]
    .groupby("provider_name")
    .size()
    .to_string()
)

print("\n--- TOP 20 ANOMALIES ---")
top_anomalies = df[df["is_anomaly"]].sort_values(
    "anomaly_score",
    ascending=False
)

print(
    top_anomalies[
        [
            "charge_date",
            "provider_name",
            "service_name",
            "resource_id",
            "daily_cost",
            "baseline_cost",
            "cost_ratio",
            "anomaly_score"
        ]
    ].head(20).to_string(index=False)
)

print("\n--- PLANTED GPU BURST CHECK: NOV 5–7 ---")
gpu_period = df[
    df["charge_date"].between("2026-11-05", "2026-11-07")
    & (df["daily_cost"] > 1000)
].sort_values(["provider_name", "charge_date"])

print(
    gpu_period[
        [
            "charge_date",
            "provider_name",
            "service_name",
            "resource_id",
            "daily_cost",
            "baseline_cost",
            "cost_ratio",
            "anomaly_prediction",
            "anomaly_score",
            "is_anomaly"
        ]
    ].to_string(index=False)
)

print("\nAnomaly detection completed.")
