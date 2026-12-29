
import pandas as pd

df = pd.read_parquet(
    "data/processed/daily_resource_cost.parquet"
)

df["charge_date"] = pd.to_datetime(df["charge_date"])

services = {
    "AWS": "Amazon Elastic Compute Cloud",
    "Azure": "Virtual Machines"
}

for provider, service in services.items():

    data = df[
        (df["provider_name"] == provider)
        & (df["service_name"] == service)
    ].copy()

    daily = (
        data.groupby("charge_date")["daily_cost"]
        .sum()
        .reset_index()
    )

    daily["period"] = daily["charge_date"].apply(
        lambda d: "Before deployment"
        if d < pd.Timestamp("2026-10-15")
        else "After deployment"
    )

    print(f"\n--- {provider} DAILY COST TREND ---")

    print(
        daily[
            daily["charge_date"].between(
                "2026-10-10", "2026-10-25"
            )
        ].to_string(index=False)
    )

print("\nDaily deployment trend check completed.")
