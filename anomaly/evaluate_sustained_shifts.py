
import pandas as pd

FILE = "data/processed/sustained_shift_results.parquet"

df = pd.read_parquet(FILE)

df["charge_date"] = pd.to_datetime(df["charge_date"])

for provider in ["AWS", "Azure"]:

    data = df[df["provider"] == provider].copy()

    print(f"\n========== {provider} ==========")

    alerts = data[data["sustained_shift"]]

    print("\nAll alert dates:")

    if alerts.empty:
        print("No alerts")
    else:
        print(
            alerts[
                [
                    "charge_date",
                    "reference_cost",
                    "current_cost",
                    "change_pct"
                ]
            ].round(2).to_string(index=False)
        )

    before = data[
        data["charge_date"] < "2026-10-15"
    ]

    after = data[
        data["charge_date"] >= "2026-10-15"
    ]

    print("\nPre-deployment alert days:",
          int(before["sustained_shift"].sum()))

    print("Post-deployment alert days:",
          int(after["sustained_shift"].sum()))

    print("Total valid evaluation days:",
          int(data["cost_ratio"].notna().sum()))

print("\nEvaluation completed.")
