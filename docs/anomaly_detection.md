# Anomaly Detection and Alerting

Scripts: anomaly/detect_anomalies.py, anomaly/evaluate_detector.py,
         anomaly/send_alerts.py, anomaly/mock_webhook_server.py

## Goal
Detect a cloud resource whose cost spikes unexpectedly and send a webhook alert (Week 4 task).

## Method
1. Aggregate focus_costs to one row per resource per day (cost and number of line items).
2. Baseline: the median cost and median line items of each resource over the period.
   Resources with fewer than 20 active days are skipped (no reliable baseline).
3. Features: log of cost, log of (cost / baseline cost), log of (items / baseline items).
4. Isolation Forest (200 trees, contamination 0.1%, fixed seed) scores how unusual each resource-day is.
5. Business rules: keep only upward spikes, at least 3x the resource's normal day AND at least $50 above normal.
6. Consecutive flagged days on one resource are grouped into one incident, with a severity
   (critical 10,000 and above, high 1,000 and above, otherwise medium, based on extra cost).

## Evaluation (against the planted GPU burst, 5 to 7 Nov)
| Detector | Caught | False alarms | Missed |
|---|---|---|---|
| Isolation Forest alone | 6 of 6 | about 340 (all tiny, lower-than-normal days) | 0 |
| Isolation Forest + business rules | 6 of 6 | 0 | 0 |

Result: 2 incidents (1 AWS EC2, 1 Azure VM), each 3 days, severity critical.

## Alerting
- Message is a webhook: an HTTP POST with a JSON body (readable text plus structured incident list).
- URL is read from the ALERT_WEBHOOK_URL environment variable. It is never committed.
- Retries: 3 attempts with 2 s and 4 s waits. A failed delivery is not marked as sent.
- Duplicate protection: data/anomaly/alert_log.jsonl records delivered incident IDs.
- Testing: anomaly/mock_webhook_server.py is a local receiver. /fail simulates an outage.

## Limitations
- The baseline uses the whole 90-day window. A live system would use only past days (rolling baseline).
- A change that hits every resource together (the 15 Oct deployment, +40%) is a level shift. It is not
  flagged here. It is visible in cost per user and on the dashboard.
- The thresholds (3x, $50, 0.1%) are tuning choices and would be tuned on real data.
- Synthetic spikes are very large, so detection is easy. Real data would be harder.
