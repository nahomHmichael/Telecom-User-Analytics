"""Read-only dashboard for the published telecom snapshot."""

import os
from pathlib import Path

import duckdb
import streamlit as st

st.set_page_config(page_title="Telecom user analytics", layout="wide")
st.title("Telecom user analytics")

database = Path(os.getenv("TELECOM_DB", "demo/telecom.duckdb"))
if not database.is_file():
    st.info("Build the demo data with uv run python -m telecom.run, then refresh.")
    st.stop()

with duckdb.connect(str(database), read_only=True) as connection:
    users = connection.execute("SELECT * FROM users ORDER BY user_id").df()

handsets = st.multiselect("Filter by handset", sorted(users["handset"].dropna().unique()))
if handsets:
    users = users[users["handset"].isin(handsets)]
if users.empty:
    st.info("No users in this selection.")
    st.stop()
summary = len(users), users["sessions"].sum(), users["traffic_bytes"].sum()
st.caption("Segments were fitted on the full snapshot. The filter changes the summaries only.")
people, sessions, traffic = st.columns(3)
people.metric("Users", f"{summary[0]:,}")
sessions.metric("Sessions", f"{int(summary[1]):,}")
traffic.metric("Traffic", f"{summary[2] / 1_000_000:,.2f} MB")

engagement, experience, proxy = st.tabs(
    ["Engagement", "Experience", "Satisfaction proxy"]
)
with engagement:
    st.subheader("Sessions and traffic by engagement segment")
    st.bar_chart(users.groupby("engagement_segment")["sessions"].sum())
    st.dataframe(users[["user_id", "sessions", "duration_seconds", "traffic_bytes"]])
with experience:
    st.subheader("User experience by handset")
    st.dataframe(
        users.groupby("handset")[
            ["mean_rtt_ms", "mean_throughput_kbps", "mean_retransmit_bytes"]
        ]
        .mean()
        .reset_index()
    )
with proxy:
    st.subheader("Distance from the weakest segments")
    st.caption(
        "This score uses network and usage metrics. It does not measure customer sentiment."
    )
    st.dataframe(
        users[
            [
                "user_id",
                "engagement_distance",
                "experience_distance",
                "satisfaction_proxy",
            ]
        ].sort_values("satisfaction_proxy", ascending=False)
    )
