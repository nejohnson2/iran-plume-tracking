"""Download wind field data from Open-Meteo API.

Retrieves u/v wind components at multiple pressure levels for
Lagrangian plume trajectory analysis. No API key required.

Usage:
    python -m src.acquire.wind
"""

import logging
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from tqdm import tqdm

import openmeteo_requests
import requests_cache
from retry_requests import retry

from config.settings import (
    ANALYSIS_END,
    BASELINE_START,
    CONFLICT_START,
    IRAN_BBOX,
    WIND_DATA_DIR,
    WIND_PRESSURE_LEVELS,
)

logger = logging.getLogger(__name__)

# Open-Meteo pressure level variable names
WIND_VARIABLES = [
    "wind_speed",
    "wind_direction",
    "windspeed",  # alternative naming
]


def _get_openmeteo_session():
    """Create a cached, retry-enabled Open-Meteo session."""
    cache_session = requests_cache.CachedSession(
        str(WIND_DATA_DIR / ".cache"), expire_after=3600
    )
    retry_session = retry(cache_session, retries=3, backoff_factor=0.5)
    return openmeteo_requests.Client(session=retry_session)


def download_wind_grid(
    start_date: str | None = None,
    end_date: str | None = None,
    bbox: dict | None = None,
    grid_spacing: float = 1.0,
    pressure_levels: list[int] | None = None,
    output_dir: Path | None = None,
) -> Path:
    """Download pressure-level wind data on a grid over Iran.

    Uses Open-Meteo Historical Forecast API for u/v wind components
    at multiple pressure levels.

    Args:
        start_date: Start date YYYY-MM-DD
        end_date: End date YYYY-MM-DD
        bbox: Bounding box {west, south, east, north}
        grid_spacing: Grid point spacing in degrees
        pressure_levels: Pressure levels in hPa
        output_dir: Output directory

    Returns:
        Path to saved NetCDF file
    """
    bbox = bbox or IRAN_BBOX
    output_dir = output_dir or WIND_DATA_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    pressure_levels = pressure_levels or WIND_PRESSURE_LEVELS

    # Use conflict period + a few days before for trajectory initialization
    start_date = start_date or str(CONFLICT_START)
    end_date = end_date or str(ANALYSIS_END)

    # Build grid of lat/lon points
    lats = np.arange(bbox["south"], bbox["north"] + grid_spacing, grid_spacing)
    lons = np.arange(bbox["west"], bbox["east"] + grid_spacing, grid_spacing)

    logger.info(
        "Downloading wind data: %d lat x %d lon points, %d pressure levels, %s to %s",
        len(lats), len(lons), len(pressure_levels), start_date, end_date,
    )

    om = _get_openmeteo_session()

    # Build variable list for all pressure levels
    # Open-Meteo uses format: wind_speed_1000hPa, wind_direction_1000hPa, etc.
    hourly_vars = []
    for level in pressure_levels:
        hourly_vars.extend([
            f"wind_speed_{level}hPa",
            f"wind_direction_{level}hPa",
        ])

    all_data = []

    for lat in tqdm(lats, desc="Downloading wind grid (lat)"):
        for lon in lons:
            try:
                params = {
                    "latitude": float(lat),
                    "longitude": float(lon),
                    "hourly": hourly_vars,
                    "start_date": start_date,
                    "end_date": end_date,
                    "wind_speed_unit": "ms",
                }

                responses = om.weather_api(
                    "https://historical-forecast-api.open-meteo.com/v1/forecast",
                    params=params,
                )
                response = responses[0]
                hourly = response.Hourly()

                # Extract time dimension
                times = pd.date_range(
                    start=pd.to_datetime(hourly.Time(), unit="s", utc=True),
                    end=pd.to_datetime(hourly.TimeEnd(), unit="s", utc=True),
                    freq=pd.Timedelta(seconds=hourly.Interval()),
                    inclusive="left",
                )

                for i, var_name in enumerate(hourly_vars):
                    values = hourly.Variables(i).ValuesAsNumpy()
                    for t_idx, t in enumerate(times):
                        all_data.append({
                            "time": t,
                            "latitude": lat,
                            "longitude": lon,
                            "variable": var_name,
                            "value": values[t_idx],
                        })

            except Exception as e:
                logger.warning("Failed for lat=%.1f, lon=%.1f: %s", lat, lon, e)

    if not all_data:
        raise RuntimeError("No wind data was downloaded successfully")

    logger.info("Converting to xarray Dataset...")
    df = pd.DataFrame(all_data)
    # Strip timezone for NetCDF compatibility
    df["time"] = pd.to_datetime(df["time"]).dt.tz_localize(None)

    # Pivot into variables
    ds_vars = {}
    for var_name in hourly_vars:
        var_df = df[df["variable"] == var_name].pivot_table(
            index="time", columns=["latitude", "longitude"], values="value"
        )

        # Parse pressure level and variable type from name
        parts = var_name.rsplit("_", 1)  # e.g., "wind_speed_1000hPa" → ["wind_speed_1000", "hPa"] no...
        # Better parsing: wind_speed_850hPa → speed at 850
        level_str = var_name.split("_")[-1].replace("hPa", "")
        base_var = var_name.rsplit(f"_{level_str}hPa", 1)[0]

        ds_vars.setdefault(base_var, {})
        ds_vars[base_var][int(level_str)] = var_df

    # Build xarray Dataset with dimensions (time, pressure_level, latitude, longitude)
    # Strip timezone info — xarray/NetCDF can't serialize tz-aware datetimes
    unique_times = pd.DatetimeIndex(sorted(df["time"].unique())).tz_localize(None)
    unique_lats = sorted(lats)
    unique_lons = sorted(lons)
    unique_levels = sorted(pressure_levels)

    data_arrays = {}
    for base_var, level_data in ds_vars.items():
        arr = np.full(
            (len(unique_times), len(unique_levels), len(unique_lats), len(unique_lons)),
            np.nan,
        )
        for level_idx, level in enumerate(unique_levels):
            if level in level_data:
                pivot = level_data[level]
                for t_idx, t in enumerate(unique_times):
                    if t in pivot.index:
                        row = pivot.loc[t]
                        for lat_idx, lat in enumerate(unique_lats):
                            for lon_idx, lon in enumerate(unique_lons):
                                if (lat, lon) in row.index:
                                    arr[t_idx, level_idx, lat_idx, lon_idx] = row[(lat, lon)]

        data_arrays[base_var] = xr.DataArray(
            arr,
            dims=["time", "pressure_level", "latitude", "longitude"],
            coords={
                "time": unique_times,
                "pressure_level": unique_levels,
                "latitude": unique_lats,
                "longitude": unique_lons,
            },
        )

    ds = xr.Dataset(data_arrays)
    ds.attrs["description"] = "Wind fields from Open-Meteo Historical Forecast API"
    ds.attrs["units_wind_speed"] = "m/s"
    ds.attrs["units_wind_direction"] = "degrees"

    # Convert wind speed + direction to u/v components
    if "wind_speed" in ds and "wind_direction" in ds:
        wind_dir_rad = np.radians(ds["wind_direction"])
        ds["u_wind"] = -ds["wind_speed"] * np.sin(wind_dir_rad)
        ds["v_wind"] = -ds["wind_speed"] * np.cos(wind_dir_rad)
        ds["u_wind"].attrs = {"units": "m/s", "long_name": "Eastward wind component"}
        ds["v_wind"].attrs = {"units": "m/s", "long_name": "Northward wind component"}

    output_path = output_dir / f"wind_{start_date}_{end_date}.nc"
    ds.to_netcdf(output_path)
    logger.info("Saved wind dataset to %s (%.1f MB)", output_path, output_path.stat().st_size / 1e6)

    return output_path


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    download_wind_grid()
