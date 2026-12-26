# =====================================================
# app.py: FinOpsFlow dashboard (Streamlit)
# Reads the dbt mart tables from DuckDB and draws charts.
# Run with: streamlit run dashboard/app.py
# =====================================================

from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

DB = Path(__file__).resolve().parent.parent / "data" / "finopsflow.duckdb"

st.set_page_config(page_title="FinOpsFlow", layout="wide")
st.title("FinOpsFlow: Cloud Cost Intelligence")
st.caption("AWS and Azure billing in one FOCUS schema, with unit economics from dbt marts")


@st.cache_data
def load(sql):
    """Run a query on the DuckDB file (read only) and return a table."""
    con = duckdb.connect(str(DB), read_only=True)
    try:
        return con.sql(sql).df()
    finally:
        con.close()


daily = load("""
    SELECT charge_date, provider_name, SUM(effective_cost) AS effective_cost
    FROM daily_cost GROUP BY 1, 2 ORDER BY 1
""")
unit = load("SELECT * FROM daily_unit_cost ORDER BY charge_date")
by_category = load("""
    SELECT service_category, provider_name, SUM(effective_cost) AS effective_cost
    FROM daily_cost GROUP BY 1, 2 ORDER BY 1
""")

unit["charge_date"] = pd.to_datetime(unit["charge_date"])
normal = unit[~unit["charge_date"].between("2026-11-05", "2026-11-07")]   # leave out the burst days
before = normal[normal["charge_date"] < "2026-10-15"]["cost_per_premium_user"].mean()
after = normal[normal["charge_date"] >= "2026-10-15"]["cost_per_premium_user"].mean()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total effective cost", f"${unit['cloud_cost'].sum():,.0f}")
c2.metric("Cost per premium user, before 15 Oct", f"${before:.2f}")
c3.metric("Cost per premium user, after 15 Oct", f"${after:.2f}", f"{100 * (after / before - 1):.1f}%", delta_color="inverse")
c4.metric("Days of data", f"{len(unit)}")

st.subheader("Daily effective cost by cloud")
fig1 = px.line(daily, x="charge_date", y="effective_cost", color="provider_name",
               labels={"charge_date": "Date", "effective_cost": "Effective cost (USD)", "provider_name": "Cloud"})
fig1.add_vline(x="2026-10-15", line_dash="dash")
st.plotly_chart(fig1, use_container_width=True)
st.caption("Dashed line: 15 Oct deployment (+40% compute cost). The spike on 5 to 7 Nov is the cost burst.")

left, right = st.columns(2)
with left:
    st.subheader("Cost per premium user")
    fig2 = px.line(unit, x="charge_date", y="cost_per_premium_user",
                   labels={"charge_date": "Date", "cost_per_premium_user": "USD per premium user"})
    fig2.add_vline(x="2026-10-15", line_dash="dash")
    st.plotly_chart(fig2, use_container_width=True)
with right:
    st.subheader("Cost by service category")
    fig3 = px.bar(by_category, x="service_category", y="effective_cost", color="provider_name", barmode="group",
                  labels={"service_category": "Category", "effective_cost": "Effective cost (USD)"})
    st.plotly_chart(fig3, use_container_width=True)