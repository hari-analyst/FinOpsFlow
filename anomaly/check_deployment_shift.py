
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

    before = data[
        data["charge_date"].between("2026-10-01", "2026-10-14")
    ]

    after = data[
        data["charge_date"].between("2026-10-15", "2026-10-28")
    ]

    before_resource = before.groupby("resource_id")["daily_cost"].mean()
    after_resource = after.groupby("resource_id")["daily_cost"].mean()

    comparison = pd.concat(
        [
            before_resource.rename("before_avg"),
            after_resource.rename("after_avg")
        ],
        axis=1
    ).dropna()

    comparison["change_pct"] = (
        (comparison["after_avg"] / comparison["before_avg"]) - 1
    ) * 100

    print(f"\n--- {provider} {service} ---")
    print("Resources compared:", len(comparison))
    print("Median cost change:", round(comparison["change_pct"].median(), 2), "%")
    print("Mean cost change:", round(comparison["change_pct"].mean(), 2), "%")
    print("Resources above 30% increase:", int((comparison["change_pct"] > 30).sum()))
    print("Resources below 10% increase:", int((comparison["change_pct"] < 10).sum()))

    print("\nSample resource comparisons:")
    print(
        comparison.sort_values(
            "change_pct", ascending=False
        ).head(10).round(2).to_string()
    )

print("\nDeployment shift diagnostic completed.")
