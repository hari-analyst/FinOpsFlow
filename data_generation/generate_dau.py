# =====================================================
# generate_dau.py
# Creates a Daily Active Users dataset: one row per day
# =====================================================

# ---------- IMPORTS ----------
import numpy as np                       # random numbers and math
import pandas as pd                      # tables and dates
from pathlib import Path                 # safe file paths

# ---------- SETTINGS ----------
SEED = 11                                # fixed seed: everyone gets identical data
START_DATE = pd.Timestamp("2026-09-01")  # same period as the AWS and Azure files
NUM_DAYS = 90                            # Sep 1 to Nov 29
START_USERS = 18_000                     # active users on day 1
DAILY_GROWTH = 0.0005                    # users grow 0.05% per day (slow and smooth)
PREMIUM_SHARE = 0.30                     # about 30% of active users are premium
WEEKEND_FACTOR = 0.88                    # weekends have 12% fewer active users

# ---------- OUTPUT LOCATION ----------
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_FILE = OUTPUT_DIR / "dau.parquet"

# ---------- BUILD THE DATA ----------
rng = np.random.default_rng(SEED)        # seeded random generator

dates = pd.date_range(START_DATE, periods=NUM_DAYS, freq="D")        # 90 consecutive dates
trend = START_USERS * (1 + DAILY_GROWTH) ** np.arange(NUM_DAYS)       # smooth compound growth
weekend = np.where(dates.dayofweek >= 5, WEEKEND_FACTOR, 1.0)         # Sat/Sun = 0.88, else 1.0
noise = rng.normal(1.0, 0.01, NUM_DAYS)                               # +/-1% random wobble

active_users = (trend * weekend * noise).round().astype(int)          # total active users per day
premium_share = np.clip(rng.normal(PREMIUM_SHARE, 0.005, NUM_DAYS), 0, 1)   # share wobbles slightly
premium_users = (active_users * premium_share).round().astype(int)    # premium users per day
api_calls = (active_users * rng.normal(42, 2, NUM_DAYS)).round().astype(int)  # ~42 calls per user

df = pd.DataFrame({
    "date": dates.date,                  # plain dates, same type as the other two files
    "active_users": active_users,
    "premium_users": premium_users,
    "api_calls": api_calls,
})

df.to_parquet(OUTPUT_FILE, index=False)  # save as Parquet

# ---------- PRINT A QUICK PREVIEW ----------
print(df.head(5))
print("...")
print(df.tail(5))
print(f"\nRows: {len(df)}  Saved to: {OUTPUT_FILE}")
