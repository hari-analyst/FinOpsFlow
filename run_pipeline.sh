cat > run_pipeline.sh << 'EOF'
#!/bin/bash
# Runs the whole FinOpsFlow pipeline in order. Activate the virtual environment first.
set -e                      # stop immediately if any step fails
cd "$(dirname "$0")"        # work from the project folder, wherever this is run from

echo "1/16 Generate AWS billing data";     python data_generation/generate_aws_cur.py
echo "2/16 Generate Azure billing data";   python data_generation/generate_azure_billing.py
echo "3/16 Generate DAU data";             python data_generation/generate_dau.py
echo "4/16 Normalize AWS to FOCUS";        python focus_engine/normalize_aws.py
echo "5/16 Normalize Azure to FOCUS";      python focus_engine/normalize_azure.py
echo "6/16 Validate FOCUS schemas";        python focus_engine/validate_focus.py
echo "7/16 Load DuckDB";                   python focus_engine/load_duckdb.py
echo "8/16 dbt run and test";              (cd finopsflow_dbt && dbt run && dbt test)
echo "9/16 Verify marts";                  python focus_engine/verify_marts.py
echo "10/16 Verify allocation";            python focus_engine/verify_allocation.py
echo "11/16 Check dashboard data";         python focus_engine/verify_dashboard_data.py
echo "12/16 Detect anomalies";             python anomaly/detect_anomalies.py
echo "13/16 Evaluate detector";            python anomaly/evaluate_detector.py
echo "14/16 Alerts (dry run)";             python anomaly/send_alerts.py --dry-run
echo "15/16 Benchmark (under 1 second)";   python benchmark/benchmark_query.py
echo "16/16 Normalization audit";          python benchmark/normalization_audit.py
echo "Pipeline finished successfully."
EOF
chmod +x run_pipeline.sh
