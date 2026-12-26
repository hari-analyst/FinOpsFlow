# Benchmark Results

Date: 2026-12-26  
Machine: macOS-27.2.1-arm64-arm-64bit (arm64), 10 CPU cores  
DuckDB version: 2.0.1, threads: 10  
Table: focus_costs, 9,900,000 rows (AWS + Azure in FOCUS format)  
Script: benchmark/benchmark_query.py  

## Mid-review requirement
Sum of EffectiveCost grouped by month over about 10 million rows must take less than 1 second.

**Result: PASS.** The slowest of 6 runs took 0.014 seconds.

## Timings (seconds)

| Query | Rows scanned | First run (cold) | Median of other runs (warm) | Slowest |
|---|---|---|---|---|
| Q1 REQUIRED: SUM(EffectiveCost) by month | 9,900,000 | 0.014 | 0.013 | 0.014 |
| Q2 cost by month, provider and ServiceCategory | 9,900,000 | 0.025 | 0.025 | 0.048 |
| Q3 cost by team and provider | 9,900,000 | 0.016 | 0.015 | 0.016 |
| Q4 one month only (October), filtered | 9,900,000 | 0.003 | 0.003 | 0.003 |
| STRESS: same query on 2x rows | 19,800,000 | 0.030 | 0.028 | 0.035 |
| Q1 on Parquet files directly | 9,900,000 | 0.030 | 0.028 | 0.030 |

Pandas comparison (same total, two columns only): load 0.13s + groupby 0.15s = 0.28s.

## Why it is fast
- Columnar storage: the query reads 2 of the 19 columns.
- Compression: less data to read from disk.
- Vectorized execution: many values processed at once.
- Parallelism: the work is split across CPU cores.
- Data sorted by ChargePeriodStart: filtered queries (Q4) can skip blocks of rows.
