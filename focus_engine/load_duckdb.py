import time
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent.parent
FOCUS_AWS = ROOT / "data" / "focus" / "focus_aws.parquet"
FOCUS_AZURE = ROOT / "data" / "focus" / "focus_azure.parquet"
DAU = ROOT / "data" / "raw" / "dau.parquet"
DB_FILE = ROOT / "data" / "finopsflow.duckdb"

for f in (FOCUS_AWS, FOCUS_AZURE, DAU):
    if not f.exists():
        raise SystemExit(f"Missing input file: {f}\nRun the earlier steps first.")

DB_FILE.parent.mkdir(parents=True, exist_ok=True)

con = duckdb.connect(str(DB_FILE))
try:
    start = time.perf_counter()

    con.execute(
        """
        CREATE OR REPLACE TABLE focus_costs AS
        SELECT * FROM read_parquet(?)
        UNION ALL BY NAME
        SELECT * FROM read_parquet(?)
        ORDER BY ChargePeriodStart
        """,
        [str(FOCUS_AWS), str(FOCUS_AZURE)],
    )
    print(f"focus_costs loaded in {time.perf_counter() - start:.1f} seconds")

    con.execute(
        """
        CREATE OR REPLACE TABLE dau AS
        SELECT * FROM read_parquet(?)
        """,
        [str(DAU)],
    )

    n_focus = con.execute("SELECT COUNT(*) FROM focus_costs").fetchone()[0]
    n_dau = con.execute("SELECT COUNT(*) FROM dau").fetchone()[0]
    print(f"focus_costs: {n_focus:,} rows")
    print(f"dau:         {n_dau:,} rows")
finally:
    con.close()

size_mb = DB_FILE.stat().st_size / 1_000_000
print(f"\nDone! Database file: {DB_FILE}  ({size_mb:.0f} MB)")
