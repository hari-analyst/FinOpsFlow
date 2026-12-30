# =====================================================
# evaluate_detector.py
# Checks the detector against the events we planted ourselves.
# =====================================================

from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SCORES = ROOT / "data" / "anomaly" / "anomaly_scores.parquet"
if not SCORES.exists():
    raise SystemExit("Run anomaly/detect_anomalies.py first.")

scores = pd.read_parquet(SCORES)
scores["charge_date"] = pd.to_datetime(scores["charge_date"])

# ---------- THE ANSWER KEY: the expensive GPU machine in each cloud, on the three burst days ----------
con = duckdb.connect()
aws_gpu = con.sql(f"""SELECT DISTINCT "lineItem/ResourceId" FROM '{ROOT}/data/raw/aws_cur.parquet'
                      WHERE "lineItem/UsageType" = 'BoxUsage:p3.8xlarge'""").fetchall()
azure_gpu = con.sql(f"""SELECT DISTINCT "ResourceId" FROM '{ROOT}/data/raw/azure_billing.parquet'
                        WHERE "MeterName" = 'NC24 GPU'""").fetchall()
con.close()
gpu_ids = {row[0] for row in aws_gpu + azure_gpu}
scores["is_truth"] = scores["resource_id"].isin(gpu_ids) & scores["charge_date"].between("2026-11-05", "2026-11-07")


def report(name, flag):
    tp = int((flag & scores["is_truth"]).sum())
    fp = int((flag & ~scores["is_truth"]).sum())
    fn = int((~flag & scores["is_truth"]).sum())
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    return [name, tp, fp, fn, f"{precision:.1%}", f"{recall:.1%}"]


table = pd.DataFrame(
    [report("Isolation Forest alone", scores["if_flag"]),
     report("Isolation Forest + business rules", scores["is_anomaly"])],
    columns=["Detector", "Caught (TP)", "False alarms (FP)", "Missed (FN)", "Precision", "Recall"])

print(f"Answer key: {int(scores['is_truth'].sum())} real anomalies (2 GPU machines x 3 burst days)\n")
print(table.to_string(index=False))

print("\nWhere are the false alarms of the model alone? (cost vs the resource's normal day)")
fa = scores[scores["if_flag"] & ~scores["is_truth"]]
print(f"  {len(fa):,} false alarms. Of these, {int((fa['ratio'] < 1).sum()):,} had LOWER cost than normal "
      f"(median cost ${fa['cost'].median():.4f}).")

print("\nDid the 15 Oct deployment (+40% on every EC2/VM) trigger alerts?")
shift = scores[scores["is_anomaly"] & scores["charge_date"].between("2026-10-15", "2026-10-31")]
print(f"  Anomalies flagged 15 to 31 Oct: {len(shift)}")
print("  A 40% rise on every machine is a LEVEL SHIFT, not a spike on one resource.")
print("  It shows up in cost per user, which is why we track unit cost as well.")

ok = table.iloc[1]["Missed (FN)"] == 0 and table.iloc[1]["False alarms (FP)"] == 0
print("\nVERDICT:", "PASS: every planted anomaly found, no false alarms." if ok else "CHECK: see the table above.")
