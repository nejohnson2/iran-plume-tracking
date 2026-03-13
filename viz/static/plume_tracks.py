"""Visualize plume trajectories overlaid on maps.

Produces trajectory maps colored by time since release and pressure level.

Usage:
    python -m viz.static.plume_tracks
"""

import logging

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D

from config.regions import OIL_INFRASTRUCTURE, INFRASTRUCTURE_COLORS
from config.settings import FIGURES_DIR, IRAN_BBOX, RESULTS_DIR

logger = logging.getLogger(__name__)

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 12,
    "figure.dpi": 150,
    "savefig.dpi": 200,
})

# Color scheme for pressure levels
LEVEL_COLORS = {
    925: "#e74c3c",  # red (boundary layer)
    850: "#f39c12",  # orange (lower troposphere)
    700: "#3498db",  # blue (mid troposphere)
    500: "#9b59b6",  # purple (upper troposphere)
}


def plot_plume_trajectories(traj_gdf: gpd.GeoDataFrame = None, output_path=None):
    """Plot all plume trajectories colored by pressure level."""
    if traj_gdf is None:
        traj_path = RESULTS_DIR / "plume_trajectories.parquet"
        if not traj_path.exists():
            logger.warning("No trajectory data found at %s", traj_path)
            return
        traj_gdf = gpd.read_parquet(traj_path)

    fig = plt.figure(figsize=(16, 12))
    ax = fig.add_subplot(111, projection=ccrs.PlateCarree())

    # Map extent: slightly larger than Iran to show plume drift
    ax.set_extent([
        IRAN_BBOX["west"] - 5,
        IRAN_BBOX["east"] + 10,
        IRAN_BBOX["south"] - 3,
        IRAN_BBOX["north"] + 5,
    ], crs=ccrs.PlateCarree())

    ax.add_feature(cfeature.BORDERS, linewidth=0.5, edgecolor="gray")
    ax.add_feature(cfeature.COASTLINE, linewidth=0.5)
    ax.add_feature(cfeature.LAND, facecolor="#f5f5f5")
    ax.add_feature(cfeature.OCEAN, facecolor="#d4e6f1")
    ax.gridlines(draw_labels=True, linewidth=0.3, alpha=0.5)

    # Plot infrastructure sites
    for site in OIL_INFRASTRUCTURE:
        color = INFRASTRUCTURE_COLORS.get(site["type"], "#888")
        ax.plot(
            site["lon"], site["lat"], marker="s", markersize=4,
            color=color, transform=ccrs.PlateCarree(), zorder=5,
        )

    # Plot trajectories grouped by cluster and pressure level
    for level in sorted(traj_gdf["pressure_level"].unique()):
        color = LEVEL_COLORS.get(level, "#666666")
        level_data = traj_gdf[traj_gdf["pressure_level"] == level]

        for cid in level_data["site_id"].unique():
            cluster_traj = level_data[level_data["site_id"] == cid].sort_values("hours_since_release")

            lons = cluster_traj["longitude"].values
            lats = cluster_traj["latitude"].values
            hours = cluster_traj["hours_since_release"].values

            # Plot trajectory line with fading alpha
            for i in range(len(lons) - 1):
                alpha = max(0.1, 1.0 - hours[i] / hours[-1] * 0.8)
                ax.plot(
                    [lons[i], lons[i + 1]], [lats[i], lats[i + 1]],
                    color=color, alpha=alpha, linewidth=1.0,
                    transform=ccrs.PlateCarree(), zorder=3,
                )

            # Mark release point
            ax.plot(
                lons[0], lats[0], marker="*", markersize=8,
                color=color, markeredgecolor="black", markeredgewidth=0.5,
                transform=ccrs.PlateCarree(), zorder=6,
            )

            # Mark endpoint
            ax.plot(
                lons[-1], lats[-1], marker="o", markersize=3,
                color=color, alpha=0.5,
                transform=ccrs.PlateCarree(), zorder=4,
            )

    # Legend
    legend_elements = [
        Line2D([0], [0], color=color, linewidth=2, label=f"{level} hPa")
        for level, color in LEVEL_COLORS.items()
        if level in traj_gdf["pressure_level"].unique()
    ]
    legend_elements.append(
        Line2D([0], [0], marker="*", color="w", markerfacecolor="red",
               markersize=10, label="Release point")
    )
    ax.legend(handles=legend_elements, loc="lower right", fontsize=9)

    n_sites = traj_gdf["site_id"].nunique()
    hours_max = traj_gdf["hours_since_release"].max()
    ax.set_title(
        f"Smoke Plume Forward Trajectories\n{n_sites} infrastructure sites, {hours_max:.0f}h forward",
        fontweight="bold",
    )

    output_path = output_path or FIGURES_DIR / "plume_trajectories.png"
    fig.savefig(output_path)
    plt.close(fig)
    logger.info("Saved plume trajectory map to %s", output_path)


def plot_plume_by_site(traj_gdf: gpd.GeoDataFrame = None, output_path=None):
    """Plot trajectories grouped by source site in a multi-panel layout."""
    if traj_gdf is None:
        traj_path = RESULTS_DIR / "plume_trajectories.parquet"
        if not traj_path.exists():
            return
        traj_gdf = gpd.read_parquet(traj_path)

    if "source_site" not in traj_gdf.columns:
        logger.warning("No source_site column; skipping per-site plot")
        return

    sites = traj_gdf["source_site"].unique()
    n_sites = min(len(sites), 6)
    ncols = min(3, n_sites)
    nrows = (n_sites + ncols - 1) // ncols

    fig, axes = plt.subplots(
        nrows, ncols, figsize=(6 * ncols, 5 * nrows),
        subplot_kw={"projection": ccrs.PlateCarree()},
    )
    if nrows == 1 and ncols == 1:
        axes = np.array([axes])
    axes = axes.flatten()

    for i, site in enumerate(sites[:n_sites]):
        ax = axes[i]
        site_data = traj_gdf[traj_gdf["source_site"] == site]

        # Center map on the release point
        center_lat = site_data["release_lat"].iloc[0]
        center_lon = site_data["release_lon"].iloc[0]
        ax.set_extent([
            center_lon - 10, center_lon + 15,
            center_lat - 5, center_lat + 8,
        ])

        ax.add_feature(cfeature.BORDERS, linewidth=0.5)
        ax.add_feature(cfeature.COASTLINE, linewidth=0.5)
        ax.add_feature(cfeature.LAND, facecolor="#f5f5f5")
        ax.gridlines(draw_labels=True, linewidth=0.2, alpha=0.3)

        for level in sorted(site_data["pressure_level"].unique()):
            color = LEVEL_COLORS.get(level, "#666")
            level_data = site_data[site_data["pressure_level"] == level]

            for cid in level_data["site_id"].unique():
                traj = level_data[level_data["site_id"] == cid].sort_values("hours_since_release")
                ax.plot(
                    traj["longitude"], traj["latitude"],
                    color=color, linewidth=1.2, alpha=0.7,
                    transform=ccrs.PlateCarree(),
                )

        # Mark release
        ax.plot(
            center_lon, center_lat, marker="*", markersize=12,
            color="red", markeredgecolor="black",
            transform=ccrs.PlateCarree(), zorder=10,
        )
        ax.set_title(site.split("(")[0].strip(), fontsize=10, fontweight="bold")

    # Hide unused axes
    for j in range(n_sites, len(axes)):
        axes[j].set_visible(False)

    fig.suptitle("Plume Trajectories by Source Site", fontsize=14, fontweight="bold")
    fig.tight_layout()

    output_path = output_path or FIGURES_DIR / "plume_by_site.png"
    fig.savefig(output_path)
    plt.close(fig)
    logger.info("Saved per-site plume map to %s", output_path)


def generate_all_plume_plots():
    """Generate all plume trajectory visualizations."""
    traj_path = RESULTS_DIR / "plume_trajectories.parquet"
    if not traj_path.exists():
        logger.warning("No trajectory data found. Run plume_trajectory analysis first.")
        return

    traj_gdf = gpd.read_parquet(traj_path)
    plot_plume_trajectories(traj_gdf)
    plot_plume_by_site(traj_gdf)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    generate_all_plume_plots()
