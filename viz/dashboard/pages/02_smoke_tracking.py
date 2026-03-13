"""Smoke Tracking dashboard page.

Plume trajectories from oil infrastructure sites overlaid on
satellite imagery with wind-driven transport visualization.
"""

import folium
import geopandas as gpd
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

from config.regions import INFRASTRUCTURE_COLORS, OIL_INFRASTRUCTURE
from config.settings import CONFLICT_START, RESULTS_DIR
from src.acquire.gibs import get_gibs_folium_layer

st.header("Smoke Tracking")
st.markdown(
    "Forward trajectories showing predicted smoke transport from oil infrastructure sites, "
    "overlaid on satellite imagery."
)


@st.cache_data
def load_trajectories():
    path = RESULTS_DIR / "plume_trajectories.parquet"
    if not path.exists():
        return None
    return gpd.read_parquet(path)


traj = load_trajectories()

if traj is None:
    st.warning("No plume trajectory data. Run the analysis pipeline first.")
    st.code("make process\nmake analyze", language="bash")
    st.stop()

# Filters
col1, col2 = st.columns(2)
with col1:
    levels = sorted(traj["pressure_level"].unique())
    selected_levels = st.multiselect("Pressure levels (hPa)", levels, default=levels)

with col2:
    sites = sorted(traj["source_site"].dropna().unique())
    selected_sites = st.multiselect("Source sites", sites, default=sites[:5])

# Filter trajectories
mask = traj["pressure_level"].isin(selected_levels)
if selected_sites:
    mask &= traj["source_site"].isin(selected_sites)
traj_filtered = traj[mask]

max_hours = st.slider(
    "Trajectory duration (hours)",
    min_value=1,
    max_value=int(traj["hours_since_release"].max()),
    value=min(48, int(traj["hours_since_release"].max())),
)
traj_filtered = traj_filtered[traj_filtered["hours_since_release"] <= max_hours]

st.metric("Trajectory Points", f"{len(traj_filtered):,}")

# Background imagery date
bg_date = st.date_input(
    "Background imagery date",
    value=pd.Timestamp(CONFLICT_START),
)

# Map
st.subheader("Trajectory Map")

LEVEL_COLORS = {925: "red", 850: "orange", 700: "blue", 500: "purple", 1000: "darkred"}

m = folium.Map(location=[32.5, 53.5], zoom_start=5, tiles=None)

# Add GIBS base layer
gibs_layer = get_gibs_folium_layer(bg_date.strftime("%Y-%m-%d"))
gibs_layer.add_to(m)

# Infrastructure markers
for site in OIL_INFRASTRUCTURE:
    folium.CircleMarker(
        [site["lat"], site["lon"]],
        radius=4,
        color=INFRASTRUCTURE_COLORS.get(site["type"], "gray"),
        fill=True,
        popup=site["name"],
    ).add_to(m)

# Plot trajectories
id_col = "site_id" if "site_id" in traj_filtered.columns else "cluster_id"

for sid in traj_filtered[id_col].unique():
    for level in traj_filtered["pressure_level"].unique():
        t = traj_filtered[
            (traj_filtered[id_col] == sid) & (traj_filtered["pressure_level"] == level)
        ].sort_values("hours_since_release")

        if len(t) < 2:
            continue

        coords = list(zip(t["latitude"], t["longitude"]))
        color = LEVEL_COLORS.get(level, "gray")
        site_name = t["source_site"].iloc[0] if "source_site" in t.columns else f"Site {sid}"

        folium.PolyLine(
            coords,
            color=color,
            weight=2,
            opacity=0.7,
            popup=f"{site_name}, {level} hPa",
        ).add_to(m)

        # Release point (star-like marker)
        folium.CircleMarker(
            coords[0],
            radius=5,
            color=color,
            fill=True,
            fill_opacity=1.0,
            popup=f"Release: {site_name}",
        ).add_to(m)

st_folium(m, width=None, height=600, returned_objects=[])

# Displacement analysis
st.subheader("Smoke Reach by Site")

endpoints = traj_filtered.loc[
    traj_filtered.groupby([id_col, "pressure_level"])["hours_since_release"].idxmax()
]
endpoints["displacement_km"] = np.sqrt(
    ((endpoints["latitude"] - endpoints["release_lat"]) * 111) ** 2
    + (
        (endpoints["longitude"] - endpoints["release_lon"])
        * 111
        * np.cos(np.radians(endpoints["latitude"]))
    )
    ** 2
)

fig = px.box(
    endpoints,
    x="source_site",
    y="displacement_km",
    color="pressure_level",
    labels={
        "displacement_km": "Displacement (km)",
        "source_site": "Source Site",
    },
    title=f"Smoke Displacement at {max_hours}h",
)
fig.update_layout(xaxis_tickangle=45)
st.plotly_chart(fig, use_container_width=True)
