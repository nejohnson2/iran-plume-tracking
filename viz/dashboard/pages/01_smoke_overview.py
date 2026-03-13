"""Smoke Overview dashboard page.

Regional satellite imagery with daily animation showing smoke plumes
from burning oil infrastructure. Uses NASA GIBS true-color tiles.
"""

import time

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from config.regions import INFRASTRUCTURE_COLORS, OIL_INFRASTRUCTURE
from config.settings import ANALYSIS_END, CONFLICT_START, GIBS_LAYERS
from src.acquire.gibs import get_gibs_folium_layer

st.header("Smoke Overview")
st.markdown(
    "Daily satellite imagery over Iran showing smoke from burning oil infrastructure. "
    "Use the date slider or play button to animate."
)

# Date range for animation
dates = pd.date_range(str(CONFLICT_START), str(ANALYSIS_END), freq="1D")

# Initialize session state
if "playing" not in st.session_state:
    st.session_state.playing = False
    st.session_state.frame_idx = 0

# Controls row
ctrl_col1, ctrl_col2, ctrl_col3 = st.columns([1, 1, 6])
with ctrl_col1:
    if st.button("Play" if not st.session_state.playing else "Pause"):
        st.session_state.playing = not st.session_state.playing
with ctrl_col2:
    speed = st.selectbox("Speed", [0.5, 1.0, 2.0], index=1, label_visibility="collapsed")

# Satellite layer selector
layer_key = st.selectbox(
    "Satellite layer",
    list(GIBS_LAYERS.keys()),
    format_func=lambda k: k.replace("_", " "),
)

# Date slider
selected_idx = st.slider(
    "Date",
    min_value=0,
    max_value=len(dates) - 1,
    value=st.session_state.frame_idx,
    format="",
)

# Sync slider with animation state
if not st.session_state.playing:
    st.session_state.frame_idx = selected_idx

current_date = dates[st.session_state.frame_idx]
st.subheader(f"{current_date.strftime('%B %d, %Y')}")

# Build map with GIBS tiles as base layer
m = folium.Map(location=[32.5, 53.5], zoom_start=6, tiles=None)

# Add GIBS true-color base layer
gibs_layer = get_gibs_folium_layer(
    current_date.strftime("%Y-%m-%d"), layer_key
)
gibs_layer.add_to(m)

# Add infrastructure markers
for site in OIL_INFRASTRUCTURE:
    color = INFRASTRUCTURE_COLORS.get(site["type"], "gray")
    folium.CircleMarker(
        [site["lat"], site["lon"]],
        radius=6,
        color=color,
        fill=True,
        fill_opacity=0.8,
        popup=folium.Popup(
            f"<b>{site['name']}</b><br>{site['type'].replace('_', ' ').title()}",
            max_width=200,
        ),
    ).add_to(m)

st_folium(m, width=None, height=650, returned_objects=[])

# Legend
with st.expander("Legend"):
    for infra_type, color in INFRASTRUCTURE_COLORS.items():
        st.markdown(
            f"<span style='color:{color}'>\u25cf</span> {infra_type.replace('_', ' ').title()}",
            unsafe_allow_html=True,
        )

# Animation loop
if st.session_state.playing:
    time.sleep(1.0 / speed)
    st.session_state.frame_idx = (st.session_state.frame_idx + 1) % len(dates)
    st.rerun()
