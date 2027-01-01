# =====================================================
# app.py: FinOpsFlow dashboard (Streamlit + Plotly)
# Reads the dbt mart tables from DuckDB (read only).
# Run from the project root:  streamlit run dashboard/app.py
# =====================================================

import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import json

# ---------- SETTINGS ----------
DB = Path(__file__).resolve().parent.parent / "data" / "finopsflow.duckdb"
DEPLOY = pd.Timestamp("2026-10-15")                       # the planted deployment
BURST_START, BURST_END = pd.Timestamp("2026-11-05"), pd.Timestamp("2026-11-07")
COLORS = {"AWS": "#E4572E", "Azure": "#3A7CA5", "premium": "#F2A541", "free": "#0F8B8D"}
GREY = "#52626F"

st.set_page_config(page_title="FinOpsFlow", layout="wide")

if not DB.exists():
    st.error(f"Database not found: {DB}. Run focus_engine/load_duckdb.py and dbt run first.")
    st.stop()


# ---------- HELPERS ----------
@st.cache_data(show_spinner=False)
def load(sql):
    """Run a query on DuckDB (read only), return a table, and close the file at once."""
    con = duckdb.connect(str(DB), read_only=True)
    try:
        return con.sql(sql).df()
    finally:
        con.close()


def show(fig):
    """Draw a Plotly chart full width (works on old and new Streamlit versions)."""
    fig.update_layout(margin=dict(l=10, r=10, t=50, b=10), legend_title_text="")
    try:
        st.plotly_chart(fig, width="stretch")
    except Exception:
        st.plotly_chart(fig, use_container_width=True)


def mark_events(fig):
    """Draw the deployment line and shade the burst days on a date chart."""
    fig.add_shape(type="line", x0=DEPLOY, x1=DEPLOY, y0=0, y1=1, xref="x", yref="paper",
                  line=dict(color=GREY, width=1.5, dash="dash"))
    fig.add_annotation(x=DEPLOY, y=1, xref="x", yref="paper", text="15 Oct deployment",
                       showarrow=False, yanchor="bottom", xanchor="right", font=dict(size=11, color=GREY))
    fig.add_shape(type="rect", x0=BURST_START, x1=BURST_END, y0=0, y1=1, xref="x", yref="paper",
                  fillcolor=GREY, opacity=0.12, line=dict(width=0), layer="below")
    fig.add_annotation(x=BURST_START, y=1, xref="x", yref="paper", text="5-7 Nov burst",
                       showarrow=False, yanchor="bottom", xanchor="left", font=dict(size=11, color=GREY))
    return fig


def money(value):
    return f"${value:,.0f}"


# ---------- LOAD THE DBT MARTS ----------
cost = load("""SELECT charge_date, provider_name, service_category, sub_account_id,
                      effective_cost, billed_cost FROM daily_cost""")
unit = load("SELECT * FROM daily_unit_cost")
alloc = load("SELECT * FROM daily_user_allocation")
teams = load("SELECT * FROM team_service_cost")

for table in (cost, unit, alloc):
    table["charge_date"] = pd.to_datetime(table["charge_date"])
teams["billing_month"] = teams["billing_month"].astype(str)

# ---------- SIDEBAR FILTERS ----------
st.sidebar.header("Filters")
providers = st.sidebar.multiselect("Cloud provider", ["AWS", "Azure"], default=["AWS", "Azure"])
first_day, last_day = cost["charge_date"].min().date(), cost["charge_date"].max().date()
picked = st.sidebar.date_input("Date range", value=(first_day, last_day), min_value=first_day, max_value=last_day)
if isinstance(picked, (tuple, list)) and len(picked) == 2:
    start, end = pd.Timestamp(picked[0]), pd.Timestamp(picked[1])
else:
    start, end = pd.Timestamp(first_day), pd.Timestamp(last_day)
if st.sidebar.button("Reload data"):
    st.cache_data.clear()
    st.rerun()
st.sidebar.caption("The provider filter applies to the cost charts. User allocation covers both clouds together.")

if not providers:
    st.warning("Pick at least one cloud provider in the sidebar.")
    st.stop()

in_range = lambda table: table[table["charge_date"].between(start, end)]
f_cost = in_range(cost[cost["provider_name"].isin(providers)])
f_alloc = in_range(alloc)

# ---------- HEADER AND KPI TILES ----------
st.title("FinOpsFlow: Cloud Cost Intelligence")
st.caption("AWS and Azure billing in one FOCUS schema, with unit economics from dbt marts")

days = max(f_cost["charge_date"].nunique(), 1)
premium_cpu = f_alloc.loc[f_alloc["user_tier"] == "premium", "cost_per_user"].mean()
free_cpu = f_alloc.loc[f_alloc["user_tier"] == "free", "cost_per_user"].mean()
k1, k2, k3, k4 = st.columns(4)
k1.metric("Total effective cost", money(f_cost["effective_cost"].sum()))
k2.metric("Average daily cost", money(f_cost["effective_cost"].sum() / days))
k3.metric("Cost per premium user (daily avg)", f"${premium_cpu:,.2f}")
k4.metric("Cost per free user (daily avg)", f"${free_cpu:,.2f}")

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Cost overview",
    "Unit economics",
    "Teams and services",
    "Pipeline health",
    "Anomaly alerts"
])

# ---------- TAB 1: COST OVERVIEW ----------
with tab1:
    by_cloud = f_cost.groupby(["charge_date", "provider_name"], as_index=False)["effective_cost"].sum()
    fig = px.line(by_cloud, x="charge_date", y="effective_cost", color="provider_name",
                  color_discrete_map=COLORS, title="Daily effective cost by cloud",
                  labels={"charge_date": "Date", "effective_cost": "Effective cost (USD)"})
    show(mark_events(fig))
    st.caption("The step on 15 Oct is the deployment (+40% compute cost). The spike on 5 to 7 Nov is the cost burst.")

    left, right = st.columns(2)
    with left:
        by_cat = f_cost.groupby(["charge_date", "service_category"], as_index=False)["effective_cost"].sum()
        show(px.area(by_cat, x="charge_date", y="effective_cost", color="service_category",
                     title="Daily cost by service category",
                     labels={"charge_date": "Date", "effective_cost": "Effective cost (USD)"}))
    with right:
        totals = f_cost.groupby(["service_category", "provider_name"], as_index=False)["effective_cost"].sum()
        show(px.bar(totals, x="service_category", y="effective_cost", color="provider_name", barmode="group",
                    color_discrete_map=COLORS, title="Total cost by category and cloud",
                    labels={"service_category": "Category", "effective_cost": "Effective cost (USD)"}))

# ---------- TAB 2: UNIT ECONOMICS ----------
with tab2:
    fig = px.line(f_alloc, x="charge_date", y="cost_per_user", color="user_tier", color_discrete_map=COLORS,
                  title="Allocated cost per user, by tier",
                  labels={"charge_date": "Date", "cost_per_user": "USD per user per day"})
    show(mark_events(fig))

    left, right = st.columns(2)
    with left:
        st.subheader("Before vs after the 15 Oct deployment")
        calm = alloc[~alloc["charge_date"].between(BURST_START, BURST_END)].copy()      # leave out the burst days
        calm["period"] = np.where(calm["charge_date"] < DEPLOY, "Before 15 Oct", "After 15 Oct")
        table = calm.pivot_table(index="user_tier", columns="period", values="cost_per_user", aggfunc="mean")
        table = table[["Before 15 Oct", "After 15 Oct"]]
        table["Change %"] = (table["After 15 Oct"] / table["Before 15 Oct"] - 1) * 100
        st.dataframe(table.round(3))
        st.caption("Average cost per user per day, burst days (5 to 7 Nov) left out.")
    with right:
        user_total = alloc.groupby("user_tier")["users"].sum()
        cost_total = alloc.groupby("user_tier")["allocated_cost"].sum()
        if "premium" in user_total.index:
            st.subheader("Who carries the cost?")
            st.metric("Premium share of users", f"{100 * user_total['premium'] / user_total.sum():.0f}%")
            st.metric("Premium share of allocated cost", f"{100 * cost_total['premium'] / cost_total.sum():.0f}%")
            st.caption("Under the dbt premium_weight assumption (a premium user loads shared systems more than a free user).")

    show(px.area(f_alloc, x="charge_date", y="allocated_cost", color="user_tier", color_discrete_map=COLORS,
                 title="Daily cloud cost allocated to each tier",
                 labels={"charge_date": "Date", "allocated_cost": "Allocated cost (USD)"}))

# ---------- TAB 3: TEAMS AND SERVICES ----------
with tab3:
    months = sorted(teams["billing_month"].unique())
    choice = st.selectbox("Billing month", ["All months"] + months)
    t = teams[teams["provider_name"].isin(providers)]
    if choice != "All months":
        t = t[t["billing_month"] == choice]

    if t.empty:
        st.info("No data for this selection.")
    else:
        left, right = st.columns(2)
        with left:
            by_team = t.groupby(["team", "service_category"], as_index=False)["effective_cost"].sum()
            show(px.bar(by_team, x="team", y="effective_cost", color="service_category",
                        title="Cost by team and service category",
                        labels={"team": "Team", "effective_cost": "Effective cost (USD)"}))
        with right:
            st.subheader("Cloud cost flow: Provider → Category → Team")

            # Aggregate the cost at each stage
            provider_cost = (
                t.groupby("provider_name")["effective_cost"]
                .sum()
                .reset_index()
            )

            category_cost = (
                t.groupby(["provider_name", "service_category"])["effective_cost"]
                .sum()
                .reset_index()
            )

            team_cost = (
                t.groupby(["provider_name", "service_category", "team"])["effective_cost"]
                .sum()
                .reset_index()
            )

            labels = ["All cloud spend"]
            node_map = {("root",): 0}

            # Create unique nodes for providers
            for provider in provider_cost["provider_name"]:
                node_map[("provider", provider)] = len(labels)
                labels.append(provider)

            # Create category nodes, unique within each provider
            for _, row in category_cost.iterrows():
                key = ("category", row["provider_name"], row["service_category"])
                if key not in node_map:
                    node_map[key] = len(labels)
                    labels.append(str(row["service_category"]))

            # Create team nodes, unique within provider and category
            for _, row in team_cost.iterrows():
                key = (
                    "team",
                    row["provider_name"],
                    row["service_category"],
                    row["team"]
                )
                if key not in node_map:
                    node_map[key] = len(labels)
                    labels.append(str(row["team"]))

            sources, targets, values = [], [], []

            # Total spend → provider
            for _, row in provider_cost.iterrows():
                sources.append(node_map[("root",)])
                targets.append(node_map[("provider", row["provider_name"])])
                values.append(float(row["effective_cost"]))

            # Provider → service category
            for _, row in category_cost.iterrows():
                sources.append(node_map[("provider", row["provider_name"])])
                targets.append(node_map[
                    ("category", row["provider_name"], row["service_category"])
                ])
                values.append(float(row["effective_cost"]))

            # Service category → team
            for _, row in team_cost.iterrows():
                sources.append(node_map[
                    ("category", row["provider_name"], row["service_category"])
                ])
                targets.append(node_map[
                    ("team", row["provider_name"], row["service_category"], row["team"])
                ])
                values.append(float(row["effective_cost"]))

            sankey = go.Figure(data=[go.Sankey(
                arrangement="snap",
                node=dict(
                    pad=18,
                    thickness=18,
                    label=labels,
                    line=dict(color="gray", width=0.5)
                ),
                link=dict(
                    source=sources,
                    target=targets,
                    value=values,
                    hovertemplate="%{source.label} → %{target.label}<br>Cost: $%{value:,.2f}<extra></extra>"
                )
            )])

            sankey.update_layout(
                title="How cloud spending flows across teams",
                height=600,
                font_size=11,
                margin=dict(l=10, r=10, t=50, b=10)
            )

            show(sankey)
            st.caption(
                "Flow width represents effective cost. "
                "The diagram uses the selected providers and billing month."
            )
        st.subheader("Cost by team and cloud (USD)")
        st.dataframe(t.pivot_table(index="team", columns="provider_name", values="effective_cost", aggfunc="sum").round(0))

# ---------- TAB 4: PIPELINE HEALTH ----------
with tab4:
    st.subheader("Rows in each layer")
    counts = load("""
        SELECT 'focus_costs (raw FOCUS table)' AS layer, COUNT(*) AS rows FROM focus_costs
        UNION ALL SELECT 'daily_cost (mart)', COUNT(*) FROM daily_cost
        UNION ALL SELECT 'daily_unit_cost (mart)', COUNT(*) FROM daily_unit_cost
        UNION ALL SELECT 'daily_user_allocation (mart)', COUNT(*) FROM daily_user_allocation
        UNION ALL SELECT 'team_service_cost (mart)', COUNT(*) FROM team_service_cost
    """)
    st.dataframe(counts)

    st.subheader("Reconciliation: do all layers agree?")
    rec = load("""
        SELECT (SELECT SUM(EffectiveCost)   FROM focus_costs)           AS raw_total,
               (SELECT SUM(effective_cost)  FROM daily_cost)            AS cost_mart_total,
               (SELECT SUM(allocated_cost)  FROM daily_user_allocation) AS allocated_total
    """).iloc[0]
    c1, c2, c3 = st.columns(3)
    c1.metric("Raw FOCUS table", money(rec["raw_total"]))
    c2.metric("daily_cost mart", money(rec["cost_mart_total"]))
    c3.metric("Allocated to users", money(rec["allocated_total"]))
    if abs(rec["raw_total"] - rec["cost_mart_total"]) < 1 and abs(rec["raw_total"] - rec["allocated_total"]) < 1:
        st.success("All three totals match: no money was created or lost between layers.")
    else:
        st.error("The totals differ. Run dbt run and dbt test, then reload the data.")

    st.subheader("Performance check")
    st.caption("Runs SUM(EffectiveCost) grouped by month on the full 9.9 million row table, three times.")
    if st.button("Run the 1-second benchmark now"):
        con = duckdb.connect(str(DB), read_only=True)
        timings = []
        for _ in range(3):
            began = time.perf_counter()
            con.execute("""SELECT date_trunc('month', ChargePeriodStart) AS month, SUM(EffectiveCost)
                           FROM focus_costs GROUP BY month ORDER BY month""").fetchall()
            timings.append(time.perf_counter() - began)
        con.close()
        slowest = max(timings)
        b1, b2 = st.columns(2)
        b1.metric("Slowest of 3 runs", f"{slowest:.3f} s")
        b2.metric("Requirement", "under 1 s")
        (st.success if slowest < 1 else st.error)(f"{'PASS' if slowest < 1 else 'FAIL'}: runs {[round(x, 3) for x in timings]} seconds")

# ---------- TAB 5: ANOMALY ALERTS ----------
with tab5:
    st.subheader("Cloud cost anomaly incidents")

    ANOMALY_FILE = (
        Path(__file__).resolve().parent.parent
        / "data" / "anomaly" / "anomalies.parquet"
    )

    ALERT_LOG = (
        Path(__file__).resolve().parent.parent
        / "data" / "anomaly" / "alert_log.jsonl"
    )

    if not ANOMALY_FILE.exists():
        st.warning(
            "Anomaly results not found. "
            "Run python anomaly/detect_anomalies.py first."
        )
    else:
        anomalies = pd.read_parquet(ANOMALY_FILE)

        if anomalies.empty:
            st.success("No cost anomalies detected.")
        else:
            anomalies["charge_date"] = pd.to_datetime(
                anomalies["charge_date"]
            )

            anomalies = anomalies.sort_values(
                ["provider_name", "resource_id", "charge_date"]
            ).reset_index(drop=True)

            # Start a new incident when the resource changes
            # or when consecutive dates are interrupted.
            new_run = (
                anomalies["provider_name"].ne(
                    anomalies["provider_name"].shift()
                )
                | anomalies["resource_id"].ne(
                    anomalies["resource_id"].shift()
                )
                | anomalies["charge_date"].diff().dt.days.ne(1)
            )

            anomalies["incident_no"] = new_run.cumsum()

            incidents = []

            for _, part in anomalies.groupby("incident_no"):
                first = part.iloc[0]

                incidents.append({
                    "Provider": first["provider_name"],
                    "Service": first["service_name"],
                    "Team": first["team"],
                    "Resource": first["resource_id"],
                    "Start date": part["charge_date"].min().date(),
                    "End date": part["charge_date"].max().date(),
                    "Anomaly days": len(part),
                    "Total cost": part["cost"].sum(),
                    "Normal cost/day": part["baseline_cost"].mean(),
                    "Extra cost": part["extra_cost"].sum(),
                    "Peak multiple": part["ratio"].max()
                })

            incident_df = pd.DataFrame(incidents)

            # KPI cards
            c1, c2, c3 = st.columns(3)

            c1.metric("Incidents detected", len(incident_df))
            c2.metric(
                "Affected resources",
                incident_df["Resource"].nunique()
            )
            c3.metric(
                "Total excess cost",
                money(incident_df["Extra cost"].sum())
            )

            st.divider()

            st.subheader("Detected incidents")

            display_df = incident_df.copy()
            display_df["Total cost"] = display_df["Total cost"].map(money)
            display_df["Normal cost/day"] = (
                display_df["Normal cost/day"].map(money)
            )
            display_df["Extra cost"] = display_df["Extra cost"].map(money)
            display_df["Peak multiple"] = (
                display_df["Peak multiple"].map(lambda x: f"{x:.1f}x")
            )

            st.dataframe(display_df, use_container_width=True)

            st.subheader("Daily anomaly details")

            st.dataframe(
                anomalies[
                    [
                        "charge_date",
                        "provider_name",
                        "service_name",
                        "team",
                        "resource_id",
                        "cost",
                        "baseline_cost",
                        "extra_cost",
                        "ratio"
                    ]
                ],
                use_container_width=True
            )

            # Delivery status from the sender's log
            st.subheader("Webhook delivery status")

            if ALERT_LOG.exists():
                sent_records = [
                    json.loads(line)
                    for line in ALERT_LOG.read_text().splitlines()
                    if line.strip()
                ]

                st.metric(
                    "Successfully delivered incident records",
                    len(sent_records)
                )
                st.caption(
                    "Delivery records are read from alert_log.jsonl. "
                    "This is not a live webhook connection."
                )
            else:
                st.info("No successful webhook deliveries are logged.")