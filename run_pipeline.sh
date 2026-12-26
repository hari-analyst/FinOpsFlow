#!/bin/bash
# Runs the whole FinOpsFlow pipeline in order. Activate the virtual environment first.
set -e                      # stop immediately if any step fails
cd "$(dirname "$0")"        # work from the project folder, wherever this is run from

echo "1/11 Generate AWS billing data";    python data_generation/generate_aws_cur.py
echo "2/11 Generate Azure billing data";  python data_generation/generate_azure_billing.py
echo "3/11 Generate DAU data";            python data_generation/generate_dau.py
echo "4/11 Normalize AWS to FOCUS";       python focus_engine/normalize_aws.py
echo "5/11 Normalize Azure to FOCUS";     python focus_engine/normalize_azure.py
echo "6/11 Validate FOCUS schemas";       python focus_engine/validate_focus.py
echo "7/11 Load DuckDB";                  python focus_engine/load_duckdb.py
echo "8/11 dbt run and test";             (cd finopsflow_dbt && dbt run && dbt test)
echo "9/11 Verify marts";                 python focus_engine/verify_marts.py
echo "10/11 Benchmark (under 1 second)";  python benchmark/benchmark_query.py
echo "11/11 Normalization audit";         python benchmark/normalization_audit.py
echo "Pipeline finished successfully."
