"""Aerosol Analysis dashboard page.

TROPOMI Aerosol Index anomaly maps and time series showing
smoke detection from UV measurements.
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import xarray as xr

from config.settings import (
    ANALYSIS_END,
    BASELINE_START,
    CACHE_DIR,
    CONFLICT_START,
    RESULTS_DIR,
)

st.header("Aerosol Analysis")
st.markdown(
    "TROPOMI UV Aerosol Index detects smoke and absorbing aerosols. "
    "Higher values indicate thicker smoke plumes."
)

PRODUCT_KEY = "l2__aer_ai"


@st.cache_data
def load_timeseries():
    path = RESULTS_DIR / f"tropomi_{PRODUCT_KEY}_timeseries.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path, parse_dates=["date"])
    return df


@st.cache_data
def load_anomaly():
    path = CACHE_DIR / f"tropomi_{PRODUCT_KEY}_anomaly.nc"
    if not path.exists():
        return None
    return xr.open_dataset(path)


ts = load_timeseries()
anomaly_ds = load_anomaly()

if ts is None and anomaly_ds is None:
    st.warning("No Aerosol Index data available. Run the processing pipeline first.")
    st.code("make process\nmake analyze", language="bash")
    st.stop()

# Time series
if ts is not None and not ts.empty:
    st.subheader("Aerosol Index Time Series")

    colors = ts["period"].map({"baseline": "#2196F3", "conflict": "#FF5722"}).fillna("#999")

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=ts["date"],
            y=ts["mean"],
            marker_color=colors.tolist(),
            name="Regional Mean",
        )
    )

    # Conflict onset line
    fig.add_vline(
        x=pd.Timestamp(CONFLICT_START),
        line_dash="dash",
        line_color="black",
    )
    fig.add_annotation(
        x=pd.Timestamp(CONFLICT_START),
        y=1,
        yref="paper",
        text="Conflict onset",
        showarrow=False,
        yshift=10,
    )

    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Aerosol Index",
        showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True)

    # Summary stats
    baseline_ts = ts[ts["period"] == "baseline"]
    conflict_ts = ts[ts["period"] == "conflict"]

    if not baseline_ts.empty and not conflict_ts.empty:
        col1, col2, col3 = st.columns(3)
        baseline_mean = baseline_ts["mean"].mean()
        conflict_mean = conflict_ts["mean"].mean()
        pct_change = ((conflict_mean - baseline_mean) / abs(baseline_mean)) * 100 if baseline_mean != 0 else 0

        col1.metric("Baseline Mean", f"{baseline_mean:.3f}")
        col2.metric("Conflict Mean", f"{conflict_mean:.3f}")
        col3.metric("Change", f"{pct_change:+.1f}%")

# Anomaly map
if anomaly_ds is not None:
    st.subheader("Aerosol Index Anomaly Map")

    # Find the z-score variable
    zscore_vars = [v for v in anomaly_ds.data_vars if "zscore" in v]
    if zscore_vars:
        zscore_var = zscore_vars[0]
        conflict_times = anomaly_ds.time.values

        if len(conflict_times) > 0:
            selected_date = st.select_slider(
                "Select date",
                options=conflict_times,
                format_func=lambda x: pd.Timestamp(x).strftime("%Y-%m-%d"),
            )

            day_data = anomaly_ds[zscore_var].sel(time=selected_date).values

            import matplotlib.pyplot as plt

            fig_map, ax = plt.subplots(figsize=(10, 6))
            lats = anomaly_ds.latitude.values
            lons = anomaly_ds.longitude.values

            vmax = max(3.0, float(np.nanmax(np.abs(day_data))))
            im = ax.pcolormesh(
                lons, lats, day_data,
                cmap="RdBu_r",
                vmin=-vmax,
                vmax=vmax,
            )
            plt.colorbar(im, ax=ax, label="Z-Score")
            ax.set_xlabel("Longitude")
            ax.set_ylabel("Latitude")
            ax.set_title(
                f"Aerosol Index Anomaly: {pd.Timestamp(selected_date).strftime('%Y-%m-%d')}"
            )
            ax.set_aspect("equal")
            st.pyplot(fig_map)
            plt.close(fig_map)
