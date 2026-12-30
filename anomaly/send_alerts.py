# =====================================================
# send_alerts.py
# Turns flagged anomalies into incidents and sends them to a webhook.
#
#   python anomaly/send_alerts.py                 -> sends to ALERT_WEBHOOK_URL (or dry run if it is not set)
#   python anomaly/send_alerts.py --dry-run       -> never sends, only saves the message
#   python anomaly/send_alerts.py --url http://localhost:8000/alert
#   python anomaly/send_alerts.py --resend        -> send again even if already sent
#   python anomaly/send_alerts.py --text-only     -> send only {"text": ...} (for Slack-style webhooks)
# =====================================================

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
ANOMALIES = ROOT / "data" / "anomaly" / "anomalies.parquet"
LOG = ROOT / "data" / "anomaly" / "alert_log.jsonl"          # which incidents were already sent
LAST_PAYLOAD = ROOT / "data" / "anomaly" / "last_payload.json"
RETRIES = 3

parser = argparse.ArgumentParser()
parser.add_argument("--url", default=os.environ.get("ALERT_WEBHOOK_URL", ""))
parser.add_argument("--dry-run", action="store_true")
parser.add_argument("--resend", action="store_true")
parser.add_argument("--text-only", action="store_true")
args = parser.parse_args()

if not ANOMALIES.exists():
    sys.exit("anomalies.parquet not found. Run anomaly/detect_anomalies.py first.")
found = pd.read_parquet(ANOMALIES)
if found.empty:
    print("No anomalies found, so there is nothing to send.")
    sys.exit(0)

# ---------- STEP 1: group consecutive days on the same resource into one incident ----------
found["charge_date"] = pd.to_datetime(found["charge_date"])
found = found.sort_values(["provider_name", "resource_id", "charge_date"]).reset_index(drop=True)
new_run = (found["resource_id"] != found["resource_id"].shift()) | (found["charge_date"].diff().dt.days != 1)
found["incident_no"] = new_run.cumsum()


def severity(extra):
    return "critical" if extra >= 10_000 else "high" if extra >= 1_000 else "medium"


incidents = []
for _, part in found.groupby("incident_no"):
    first = part.iloc[0]
    start, end = part["charge_date"].min().date(), part["charge_date"].max().date()
    extra = float(part["extra_cost"].sum())
    incidents.append({
        "incident_id": hashlib.sha1(f"{first['provider_name']}|{first['resource_id']}|{start}".encode()).hexdigest()[:12],
        "severity": severity(extra),
        "provider": first["provider_name"],
        "service": first["service_name"],
        "category": first["service_category"],
        "team": first["team"],
        "resource_id": first["resource_id"],
        "start_date": str(start),
        "end_date": str(end),
        "days": int(len(part)),
        "total_cost": round(float(part["cost"].sum()), 2),
        "normal_cost_per_day": round(float(first["baseline_cost"]), 2),
        "extra_cost": round(extra, 2),
        "peak_multiple": round(float(part["ratio"].max()), 1),
    })
incidents.sort(key=lambda i: i["extra_cost"], reverse=True)

# ---------- STEP 2: skip incidents that were already sent ----------
already = set()
if LOG.exists() and not args.resend:
    already = {json.loads(line)["incident_id"] for line in LOG.read_text().splitlines() if line.strip()}
todo = [i for i in incidents if i["incident_id"] not in already]
print(f"{len(incidents)} incident(s) found, {len(incidents) - len(todo)} already sent, {len(todo)} to send.")
if not todo:
    print("Nothing new to send.")
    sys.exit(0)

# ---------- STEP 3: write the message ----------
lines = [f"FinOpsFlow cost alert: {len(todo)} incident(s) detected"]
for i in todo:
    lines.append(f"[{i['severity'].upper()}] {i['provider']} {i['service']} ({i['team']}): "
                 f"{i['start_date']} to {i['end_date']}, ${i['total_cost']:,.0f} spent vs ${i['normal_cost_per_day']:,.2f} "
                 f"normal per day, peak {i['peak_multiple']:,.0f}x normal, ${i['extra_cost']:,.0f} above normal. "
                 f"Resource: {i['resource_id'].split('/')[-1]}")
text = "\n".join(lines)
payload = {"text": text}
if not args.text_only:
    payload.update({"source": "FinOpsFlow", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "incident_count": len(todo), "incidents": todo})
LAST_PAYLOAD.write_text(json.dumps(payload, indent=2))

# ---------- STEP 4: send, with retries ----------
if args.dry_run or not args.url:
    reason = "dry run" if args.dry_run else "no webhook URL set (ALERT_WEBHOOK_URL)"
    print(f"\nNOT SENT ({reason}). Message that would be sent:\n\n{text}\n\nFull payload saved to {LAST_PAYLOAD}")
    sys.exit(0)

for attempt in range(1, RETRIES + 1):
    try:
        reply = requests.post(args.url, json=payload, timeout=10)
        if reply.status_code < 300:
            with LOG.open("a") as file:
                for i in todo:
                    file.write(json.dumps({"incident_id": i["incident_id"], "sent_at": datetime.now().isoformat(timespec="seconds"),
                                           "url": args.url.split("?")[0]}) + "\n")
            print(f"SENT: HTTP {reply.status_code} on attempt {attempt}. {len(todo)} incident(s) delivered.")
            sys.exit(0)
        print(f"Attempt {attempt}/{RETRIES}: the receiver answered HTTP {reply.status_code}")
    except requests.RequestException as error:
        print(f"Attempt {attempt}/{RETRIES}: could not reach the receiver ({type(error).__name__})")
    if attempt < RETRIES:
        wait = 2 ** attempt
        print(f"  waiting {wait} seconds before trying again")
        time.sleep(wait)

print("FAILED: the alert was not delivered. It is NOT marked as sent, so the next run will try again.")
sys.exit(1)