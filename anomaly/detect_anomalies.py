# =====================================================
# detect_anomalies.py
# Finds unusual cost spikes per resource with an Isolation Forest.
# Input : data/finopsflow.duckdb (table focus_costs)
# Output: data/anomaly/anomaly_scores.parquet (every resource-day, scored)
#         data/anomaly/anomalies.parquet      (only the flagged spikes)
# =====================================================

import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

# ---------- SETTINGS ----------
ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "finopsflow.duckdb"
OUT_DIR = ROOT / "data" / "anomaly"
OUT_DIR.mkdir(parents=True, exist_ok=True)

MIN_DAYS = 20            # a resource needs at least 20 active days to have a reliable "normal"
CONTAMINATION = 0.001    # the model flags about 0.1% of resource-days as the most unusual
MIN_RATIO = 3.0          # business rule 1: cost must be at least 3x the resource's normal day
MIN_EXTRA = 50.0         # business rule 2: and at least $50 above normal (ignore tiny amounts)
SEED = 42

if not DB.exists():
    raise SystemExit(f"Database not found: {DB}\nRun focus_engine/load_duckdb.py first.")

# ---------- STEP 1: one row per resource per day ----------
began = time.perf_counter()
con = duckdb.connect(str(DB), read_only=True)
daily = con.sql("""
    SELECT ProviderName                    AS provider_name,
           ResourceId                      AS resource_id,
           ANY_VALUE(ServiceName)          AS service_name,
           ANY_VALUE(ServiceCategory)      AS service_category,
           ANY_VALUE(x_Team)               AS team,
           CAST(ChargePeriodStart AS DATE) AS charge_date,
           SUM(EffectiveCost)              AS cost,
           COUNT(*)                        AS line_items
    FROM focus_costs
    GROUP BY ProviderName, ResourceId, CAST(ChargePeriodStart AS DATE)
""").df()
con.close()
daily["charge_date"] = pd.to_datetime(daily["charge_date"])
print(f"Step 1: {len(daily):,} resource-days from {daily['resource_id'].nunique():,} resources "
      f"({time.perf_counter() - began:.1f}s)")

# ---------- STEP 2: what is "normal" for each resource? ----------
group = daily.groupby(["provider_name", "resource_id"])
daily["active_days"] = group["cost"].transform("count")
daily["baseline_cost"] = group["cost"].transform("median")      # the typical day (median ignores spikes)
daily["baseline_items"] = group["line_items"].transform("median")
data = daily[daily["active_days"] >= MIN_DAYS].copy()
print(f"Step 2: kept {len(data):,} resource-days from resources with at least {MIN_DAYS} active days")

# ---------- STEP 3: features for the model ----------
data["log_cost"] = np.log1p(data["cost"])                                          # how big, on a log scale
data["log_cost_ratio"] = np.log((data["cost"] + 1e-6) / (data["baseline_cost"] + 1e-6))   # vs its own normal
data["log_items_ratio"] = np.log(data["line_items"] / data["baseline_items"])      # activity vs its own normal
FEATURES = ["log_cost", "log_cost_ratio", "log_items_ratio"]

# ---------- STEP 4: Isolation Forest ----------
model = IsolationForest(n_estimators=200, contamination=CONTAMINATION, random_state=SEED, n_jobs=1)
model.fit(data[FEATURES])
data["anomaly_score"] = -model.score_samples(data[FEATURES])     # higher = more unusual
data["if_flag"] = model.predict(data[FEATURES]) == -1
print(f"Step 4: Isolation Forest flagged {int(data['if_flag'].sum()):,} resource-days as unusual")

# ---------- STEP 5: business rules (only real, material spikes) ----------
data["ratio"] = data["cost"] / data["baseline_cost"].clip(lower=0.01)
data["extra_cost"] = data["cost"] - data["baseline_cost"]
data["is_anomaly"] = data["if_flag"] & (data["ratio"] >= MIN_RATIO) & (data["extra_cost"] >= MIN_EXTRA)
print(f"Step 5: after the business rules, {int(data['is_anomaly'].sum()):,} anomalies remain")

# ---------- STEP 6: save ----------
columns = ["provider_name", "resource_id", "service_name", "service_category", "team", "charge_date",
           "cost", "line_items", "baseline_cost", "ratio", "extra_cost", "anomaly_score", "if_flag", "is_anomaly"]
data[columns].to_parquet(OUT_DIR / "anomaly_scores.parquet", index=False)
flagged = data[data["is_anomaly"]][columns].sort_values("extra_cost", ascending=False)
flagged.to_parquet(OUT_DIR / "anomalies.parquet", index=False)

print("\nFlagged anomalies:")
show = flagged[["provider_name", "service_name", "charge_date", "cost", "baseline_cost", "ratio", "extra_cost"]].copy()
show["charge_date"] = show["charge_date"].dt.date
print(show.round(1).to_string(index=False))
print(f"\nSaved to: {OUT_DIR}")
