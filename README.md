# FinOpsFlow: Cloud Cost Intelligence and Unit Economics Engine

A FinOps data pipeline that turns raw AWS and Azure billing data into one standard
format (FinOps FOCUS), stores it in a fast analytical database, and answers
unit-economics questions such as "what does one premium user cost us per day?".

All data is synthetic, generated with fixed seeds so every run gives identical results.

## Architecture

```
AWS bill (4.95M rows) ---+                                   +--> daily_cost
                         +--> FOCUS normalization --> DuckDB +--> daily_unit_cost
Azure bill (4.95M rows) -+     (19 columns)          (dbt)   |
DAU data (90 rows) ------------------------------------------+
```

| Layer | Tool | Folder |
|---|---|---|
| Data generation | Python, NumPy, PyArrow | data_generation/ |
| FOCUS normalization | Python and DuckDB SQL | focus_engine/ |
| Database | DuckDB (OLAP) | data/finopsflow.duckdb |
| Transformation and tests | dbt | finopsflow_dbt/ |
| Benchmark and audit | Python | benchmark/ |
| Dashboard | Streamlit and Plotly | dashboard/ |

## Planted events (for dashboards and anomaly detection)

1. **Bad deployment, 15 Oct 2026:** EC2 and Virtual Machines cost +40%.
2. **Cost burst, 5 to 7 Nov 2026:** one expensive GPU machine in each cloud.

## Setup (macOS)

```bash
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run everything

```bash
./run_pipeline.sh
```

Or step by step:

| # | Command | Result |
|---|---|---|
| 1 | python data_generation/generate_aws_cur.py | data/raw/aws_cur.parquet |
| 2 | python data_generation/generate_azure_billing.py | data/raw/azure_billing.parquet |
| 3 | python data_generation/generate_dau.py | data/raw/dau.parquet |
| 4 | python focus_engine/normalize_aws.py | data/focus/focus_aws.parquet |
| 5 | python focus_engine/normalize_azure.py | data/focus/focus_azure.parquet |
| 6 | python focus_engine/validate_focus.py | schema check: PASS |
| 7 | python focus_engine/load_duckdb.py | data/finopsflow.duckdb |
| 8 | cd finopsflow_dbt, then dbt run and dbt test | staging views, marts and tests |
| 9 | python benchmark/benchmark_query.py | docs/benchmark_results.md |
| 10 | python benchmark/normalization_audit.py | docs/normalization_audit.md |
| 11 | streamlit run dashboard/app.py | dashboard at localhost:8501 |
| 12 | python anomaly/detect_anomalies.py | data/anomaly/anomalies.parquet |
| 13 | python anomaly/evaluate_detector.py | precision and recall vs planted events |
| 14 | python anomaly/mock_webhook_server.py (terminal in green colour), then python anomaly/send_alerts.py --url http://localhost:8000/alert	| webhook alert delivered

## Results so far

| Check | Result |
|---|---|
| Rows in focus_costs (AWS + Azure) | 9,900,000 |
| Required query: SUM(EffectiveCost) by month | 0.014 seconds (limit 1 second), PASS |
| Normalization audit (EC2 vs Azure VM) | identical 19-column FOCUS schema |
| dbt tests | 20 passing , 0 failing |
| Cost per premium user, before vs after 15 Oct | 4.668 to 5.656 , about 21.2% increase |

## Documentation

- docs/data_sources.md: the synthetic datasets and planted events
- docs/focus_column_mapping.md and docs/focus_column_mapping_azure.md: column mappings
- docs/database_schema.md: DuckDB tables
- docs/dbt_models.md: dbt layers, models and tests
- docs/benchmark_results.md: performance evidence
- docs/normalization_audit.md: AWS EC2 vs Azure VM audit

## Roadmap

- Week 3: unit-economics allocation of shared costs in dbt, dashboard scaffolding
- Week 4: anomaly detection with Isolation Forest and a webhook alert, Sankey diagram