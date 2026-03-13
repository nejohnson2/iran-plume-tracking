"""Streamlit dashboard for Iran Smoke Monitoring.

Multi-page interactive dashboard for visualizing and tracking smoke
from burning oil infrastructure using satellite imagery.

Usage:
    streamlit run viz/dashboard/app.py
"""

import sys
from pathlib import Path

# Ensure project root is on sys.path so `config` and `src` are importable
_PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import streamlit as st

st.set_page_config(
    page_title="Iran Smoke Monitoring",
    page_icon="🌫️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Define pages
smoke_page = st.Page("pages/01_smoke_overview.py", title="Smoke Overview", icon="🌫️")
tracking_page = st.Page("pages/02_smoke_tracking.py", title="Smoke Tracking", icon="💨")
site_page = st.Page("pages/03_site_detail.py", title="Site Detail", icon="🛰️")
aerosol_page = st.Page("pages/04_aerosol_analysis.py", title="Aerosol Analysis", icon="📊")

pg = st.navigation([smoke_page, tracking_page, site_page, aerosol_page])

# Sidebar info
with st.sidebar:
    st.title("Iran Smoke Monitor")
    st.markdown("""
    Satellite-based visualization and tracking of smoke from oil
    infrastructure fires during the 2026 Iran conflict.

    **Data Sources:**
    - NASA GIBS (satellite true-color imagery)
    - Sentinel-5P TROPOMI (aerosol index)
    - Sentinel-2 (high-res optical)
    - Open-Meteo (wind fields)

    **Analysis Period:**
    - Baseline: Feb 1-27, 2026
    - Conflict: Feb 28+, 2026
    """)

pg.run()
