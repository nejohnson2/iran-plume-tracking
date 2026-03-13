"""Lagrangian forward trajectory model for smoke plume tracking.

Advects particles released at oil infrastructure sites using interpolated
wind fields. Simulates smoke transport at multiple pressure levels over
24-72 hours from conflict onset.

Usage:
    python -m src.analyze.plume_trajectory
"""

import logging
from datetime import timedelta

import geopandas as gpd
import numpy as np
import pandas as pd
import xarray as xr
from scipy.interpolate import RegularGridInterpolator
from tqdm import tqdm

from config.regions import OIL_INFRASTRUCTURE
from config.settings import (
    CACHE_DIR,
    CONFLICT_START,
    PLUME_TIMESTEP_HOURS,
    PLUME_TRAJECTORY_HOURS,
    RESULTS_DIR,
    WIND_PRESSURE_LEVELS,
)
from src.utils.geo import EARTH_RADIUS_KM

logger = logging.getLogger(__name__)


def build_wind_interpolators(
    ds: xr.Dataset, pressure_level: int
) -> tuple:
    """Build scipy RegularGridInterpolators for u and v wind at a given pressure level.

    Args:
        ds: Wind dataset with dims (time, pressure_level, latitude, longitude)
        pressure_level: Pressure level in hPa

    Returns:
        Tuple of (u_interp, v_interp, time_hours) where interpolators
        accept (time_hours, lat, lon) and return wind in m/s.
    """
    # Select pressure level
    ds_level = ds.sel(pressure_level=pressure_level)

    # Convert time to hours since first timestep for interpolation
    times = pd.DatetimeIndex(ds_level.time.values)
    time_hours = (times - times[0]).total_seconds().values / 3600

    lats = ds_level.latitude.values
    lons = ds_level.longitude.values

    u_data = ds_level["u_wind"].values  # shape: (time, lat, lon)
    v_data = ds_level["v_wind"].values

    # Replace NaN with 0 for interpolation (edges of domain)
    u_data = np.nan_to_num(u_data, nan=0.0)
    v_data = np.nan_to_num(v_data, nan=0.0)

    u_interp = RegularGridInterpolator(
        (time_hours, lats, lons), u_data,
        bounds_error=False, fill_value=0.0,
    )
    v_interp = RegularGridInterpolator(
        (time_hours, lats, lons), v_data,
        bounds_error=False, fill_value=0.0,
    )

    return u_interp, v_interp, times[0]


def advect_particle(
    lat0: float,
    lon0: float,
    release_time: pd.Timestamp,
    u_interp,
    v_interp,
    t0_reference: pd.Timestamp,
    duration_hours: int = 72,
    dt_hours: float = 1.0,
) -> list[dict]:
    """Advect a single particle using wind interpolators.

    Uses simple Euler forward integration:
        lat += v * dt / R_earth
        lon += u * dt / (R_earth * cos(lat))

    Args:
        lat0, lon0: Release position
        release_time: Release time
        u_interp, v_interp: Wind interpolators (time_hours, lat, lon) → m/s
        t0_reference: Reference time (time=0) for the interpolators
        duration_hours: Total advection duration
        dt_hours: Timestep in hours

    Returns:
        List of dicts with time, lat, lon for each step
    """
    dt_seconds = dt_hours * 3600
    n_steps = int(duration_hours / dt_hours)

    # Time offset from interpolator reference
    t_offset_hours = (release_time - t0_reference).total_seconds() / 3600

    trajectory = [{
        "time": release_time,
        "latitude": lat0,
        "longitude": lon0,
        "hours_since_release": 0.0,
    }]

    lat, lon = lat0, lon0

    for step in range(n_steps):
        t_hours = t_offset_hours + step * dt_hours
        point = np.array([[t_hours, lat, lon]])

        u = float(u_interp(point)[0])  # m/s eastward
        v = float(v_interp(point)[0])  # m/s northward

        # Convert m/s to degree displacement
        dlat = (v * dt_seconds) / (EARTH_RADIUS_KM * 1000) * (180 / np.pi)
        dlon = (u * dt_seconds) / (EARTH_RADIUS_KM * 1000 * np.cos(np.radians(lat))) * (180 / np.pi)

        lat += dlat
        lon += dlon

        trajectory.append({
            "time": release_time + timedelta(hours=(step + 1) * dt_hours),
            "latitude": lat,
            "longitude": lon,
            "hours_since_release": (step + 1) * dt_hours,
        })

    return trajectory


def run_plume_trajectories(
    wind_path: str | None = None,
    trajectory_hours: int | None = None,
    pressure_levels: list[int] | None = None,
    site_types: list[str] | None = None,
) -> gpd.GeoDataFrame:
    """Run forward trajectories from oil infrastructure sites.

    Args:
        wind_path: Path to processed wind NetCDF
        trajectory_hours: Duration of forward trajectory
        pressure_levels: Pressure levels to run trajectories at
        site_types: Filter to specific infrastructure types (e.g., ["refinery"])

    Returns:
        GeoDataFrame with all trajectory points
    """
    trajectory_hours = trajectory_hours or PLUME_TRAJECTORY_HOURS
    pressure_levels = pressure_levels or [925, 850, 700]  # Most relevant for smoke transport

    # Build sites DataFrame from infrastructure coordinates
    sites = pd.DataFrame([
        {
            "site_id": i,
            "source_site": s["name"],
            "centroid_lat": s["lat"],
            "centroid_lon": s["lon"],
            "type": s["type"],
        }
        for i, s in enumerate(OIL_INFRASTRUCTURE)
    ])

    if site_types:
        sites = sites[sites["type"].isin(site_types)]

    logger.info("Running trajectories for %d infrastructure sites", len(sites))

    # Release time: conflict onset (tz-naive to match wind data)
    release_time = pd.Timestamp(f"{CONFLICT_START} 12:00")

    # Load wind data
    wind_path = wind_path or CACHE_DIR / "wind_processed.nc"
    if not wind_path.exists():
        raise FileNotFoundError(f"Processed wind data not found at {wind_path}")

    ds = xr.open_dataset(wind_path)

    all_trajectories = []

    for level in pressure_levels:
        logger.info("Building interpolators for %d hPa", level)
        try:
            u_interp, v_interp, t0_ref = build_wind_interpolators(ds, level)
        except Exception as e:
            logger.warning("Failed to build interpolators for %d hPa: %s", level, e)
            continue

        for _, site in tqdm(
            sites.iterrows(),
            total=len(sites),
            desc=f"Trajectories at {level} hPa",
        ):
            try:
                traj = advect_particle(
                    lat0=site["centroid_lat"],
                    lon0=site["centroid_lon"],
                    release_time=release_time,
                    u_interp=u_interp,
                    v_interp=v_interp,
                    t0_reference=t0_ref,
                    duration_hours=trajectory_hours,
                    dt_hours=PLUME_TIMESTEP_HOURS,
                )

                for point in traj:
                    point["site_id"] = site["site_id"]
                    point["pressure_level"] = level
                    point["release_lat"] = site["centroid_lat"]
                    point["release_lon"] = site["centroid_lon"]
                    point["source_site"] = site["source_site"]

                all_trajectories.extend(traj)

            except Exception as e:
                logger.warning(
                    "Failed trajectory for %s at %d hPa: %s",
                    site["source_site"], level, e,
                )

    ds.close()

    if not all_trajectories:
        logger.warning("No trajectories computed successfully")
        return gpd.GeoDataFrame()

    traj_df = pd.DataFrame(all_trajectories)

    # Convert to GeoDataFrame
    from shapely.geometry import Point
    geometry = [Point(row["longitude"], row["latitude"]) for _, row in traj_df.iterrows()]
    traj_gdf = gpd.GeoDataFrame(traj_df, geometry=geometry, crs="EPSG:4326")

    # Save
    output_path = RESULTS_DIR / "plume_trajectories.parquet"
    traj_gdf.to_parquet(output_path)
    logger.info(
        "Saved %d trajectory points (%d sites, %d levels) to %s",
        len(traj_gdf),
        traj_gdf["site_id"].nunique(),
        len(pressure_levels),
        output_path,
    )

    return traj_gdf


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    run_plume_trajectories()
