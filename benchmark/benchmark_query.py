# =====================================================
# benchmark_query.py
# Times the mid-review query: SUM(EffectiveCost) grouped by month,
# over ~10 million rows. Also writes docs/benchmark_results.md.
# =====================================================

import os                                # CPU count
import platform                          # computer info
import statistics                        # median
import time                              # stopwatch
from datetime import date                # today's date for the report
from pathlib import Path                 # safe file paths

import duckdb                            # the database engine
import pandas as pd                      # used only for a comparison race

# ---------- SETTINGS ----------
ROOT = Path(__file__).resolve().parent.parent
DB_FILE = ROOT / "data" / "finopsflow.duckdb"
AWS = ROOT / "data" / "focus" / "focus_aws.parquet"
AZURE = ROOT / "data" / "focus" / "focus_azure.parquet"
REPORT = ROOT / "docs" / "benchmark_results.md"
RUNS = 6                                 # how many times each query is timed
LIMIT_SECONDS = 1.0                      # the mid-review requirement

if not DB_FILE.exists():
    raise SystemExit(f"Database not found: {DB_FILE}\nRun focus_engine/load_duckdb.py first.")

# read_only=True: we only measure, so we cannot change the data by accident
con = duckdb.connect(str(DB_FILE), read_only=True)
total_rows = con.sql("SELECT COUNT(*) FROM focus_costs").fetchall()[0][0]
threads = con.sql("SELECT current_setting('threads')").fetchall()[0][0]


def time_query(sql, runs=RUNS):
    """Run a query several times; return a list of times in seconds."""
    times = []
    for _ in range(runs):
        start = time.perf_counter()              # start the stopwatch
        con.execute(sql).fetchall()              # run it and fetch every result row
        times.append(time.perf_counter() - start)
    return times


# ---------- THE QUERIES WE RACE ----------
MAIN_QUERY = """
    SELECT date_trunc('month', ChargePeriodStart) AS month,
           SUM(EffectiveCost) AS effective_cost
    FROM focus_costs
    GROUP BY month
    ORDER BY month
"""

QUERIES = {
    "Q1 REQUIRED: SUM(EffectiveCost) by month": MAIN_QUERY,
    "Q2 cost by month, provider and ServiceCategory": """
        SELECT date_trunc('month', ChargePeriodStart) AS month, ProviderName, ServiceCategory,
               SUM(EffectiveCost) AS effective_cost
        FROM focus_costs
        GROUP BY ALL
        ORDER BY ALL
    """,
    "Q3 cost by team and provider": """
        SELECT x_Team, ProviderName, SUM(EffectiveCost) AS effective_cost
        FROM focus_costs
        GROUP BY ALL
        ORDER BY ALL
    """,
    "Q4 one month only (October), filtered": """
        SELECT ServiceCategory, SUM(EffectiveCost) AS effective_cost
        FROM focus_costs
        WHERE ChargePeriodStart >= TIMESTAMP '2026-10-01'
          AND ChargePeriodStart <  TIMESTAMP '2026-11-01'
        GROUP BY ServiceCategory
        ORDER BY ServiceCategory
    """,
}

print(f"Table focus_costs: {total_rows:,} rows | CPU cores: {os.cpu_count()} | DuckDB threads: {threads}")
print("\n=== The answer to the required question ===")
print(con.sql(MAIN_QUERY).df())

# ---------- RACE 1: the four queries on the database table ----------
results = []                                     # (name, rows scanned, first, median of the rest, slowest)
print("\n=== Timing (seconds) ===")
for name, sql in QUERIES.items():
    t = time_query(sql)
    first, warm_median, slowest = t[0], statistics.median(t[1:]), max(t)
    results.append((name, total_rows, first, warm_median, slowest))
    print(f"{name}\n   first run {first:.3f}s | median of other runs {warm_median:.3f}s | slowest {slowest:.3f}s")

# ---------- RACE 2: stress test on double the rows (about 19.8 million) ----------
STRESS = """
    SELECT date_trunc('month', ChargePeriodStart) AS month, SUM(EffectiveCost) AS effective_cost
    FROM (SELECT ChargePeriodStart, EffectiveCost FROM focus_costs
          UNION ALL
          SELECT ChargePeriodStart, EffectiveCost FROM focus_costs)
    GROUP BY month ORDER BY month
"""
t = time_query(STRESS, runs=4)
stress = ("STRESS: same query on 2x rows", total_rows * 2, t[0], statistics.median(t[1:]), max(t))
results.append(stress)
print(f"\n{stress[0]} ({stress[1]:,} rows)\n   first run {stress[2]:.3f}s | median {stress[3]:.3f}s | slowest {stress[4]:.3f}s")

# ---------- RACE 3: DuckDB straight on the Parquet files (no database) ----------
PARQUET = f"""
    SELECT date_trunc('month', ChargePeriodStart) AS month, SUM(EffectiveCost) AS effective_cost
    FROM (SELECT ChargePeriodStart, EffectiveCost FROM '{AWS}'
          UNION ALL
          SELECT ChargePeriodStart, EffectiveCost FROM '{AZURE}')
    GROUP BY month ORDER BY month
"""
t = time_query(PARQUET, runs=3)
parquet = ("Q1 on Parquet files directly", total_rows, t[0], statistics.median(t[1:]), max(t))
results.append(parquet)
print(f"\n{parquet[0]}\n   first run {parquet[2]:.3f}s | median {parquet[3]:.3f}s | slowest {parquet[4]:.3f}s")

con.close()                                      # let go of the file

# ---------- RACE 4: pandas on the same job (for comparison) ----------
pandas_note = "not run"
try:
    cols = ["ChargePeriodStart", "EffectiveCost"]
    t0 = time.perf_counter()
    df = pd.concat([pd.read_parquet(AWS, columns=cols), pd.read_parquet(AZURE, columns=cols)])
    read_time = time.perf_counter() - t0                         # loading the two columns into memory
    t1 = time.perf_counter()
    df["month"] = df["ChargePeriodStart"].dt.year * 100 + df["ChargePeriodStart"].dt.month
    df.groupby("month")["EffectiveCost"].sum()                   # the same total, in pandas
    group_time = time.perf_counter() - t1
    pandas_note = f"load {read_time:.2f}s + groupby {group_time:.2f}s = {read_time + group_time:.2f}s"
    print(f"\nRace 4, pandas (2 columns only): {pandas_note}")
    del df
except MemoryError:
    pandas_note = "ran out of memory"
    print("\nRace 4, pandas ran out of memory (that is itself a result).")

# ---------- THE VERDICT ----------
main = results[0]
passed = main[4] < LIMIT_SECONDS                 # even the slowest run must be under the limit
verdict = "PASS" if passed else "FAIL"
print(f"\n=== VERDICT: {verdict} === Q1 slowest run {main[4]:.3f}s vs limit {LIMIT_SECONDS:.1f}s "
      f"on {total_rows:,} rows")

# ---------- WRITE THE EVIDENCE FILE ----------
lines = [
    "# Benchmark Results",
    "",
    f"Date: {date.today()}  ",
    f"Machine: {platform.platform()} ({platform.machine()}), {os.cpu_count()} CPU cores  ",
    f"DuckDB version: {duckdb.__version__}, threads: {threads}  ",
    f"Table: focus_costs, {total_rows:,} rows (AWS + Azure in FOCUS format)  ",
    f"Script: benchmark/benchmark_query.py  ",
    "",
    "## Mid-review requirement",
    "Sum of EffectiveCost grouped by month over about 10 million rows must take less than 1 second.",
    "",
    f"**Result: {verdict}.** The slowest of {RUNS} runs took {main[4]:.3f} seconds.",
    "",
    "## Timings (seconds)",
    "",
    "| Query | Rows scanned | First run (cold) | Median of other runs (warm) | Slowest |",
    "|---|---|---|---|---|",
]
for name, n, first, warm, slow in results:
    lines.append(f"| {name} | {n:,} | {first:.3f} | {warm:.3f} | {slow:.3f} |")
lines += [
    "",
    f"Pandas comparison (same total, two columns only): {pandas_note}.",
    "",
    "## Why it is fast",
    "- Columnar storage: the query reads 2 of the 19 columns.",
    "- Compression: less data to read from disk.",
    "- Vectorized execution: many values processed at once.",
    "- Parallelism: the work is split across CPU cores.",
    "- Data sorted by ChargePeriodStart: filtered queries (Q4) can skip blocks of rows.",
]
REPORT.parent.mkdir(parents=True, exist_ok=True)
REPORT.write_text("\n".join(lines) + "\n")
print(f"\nEvidence written to: {REPORT}")