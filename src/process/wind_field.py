"""Process wind field data for plume trajectory computation.

Loads raw wind NetCDF, ensures u/v components are available,
and provides interpolation utilities for the trajectory model.

Usage:
    python -m src.process.wind_field
"""

import logging
from pathlib import Path

import numpy as np
import xarray as xr

from config.settings import CACHE_DIR, WIND_DATA_DIR

logger = logging.getLogger(__name__)


def load_wind_dataset(data_dir: Path | None = None) -> xr.Dataset:
    """Load the wind NetCDF dataset."""
    data_dir = data_dir or WIND_DATA_DIR
    nc_files = sorted(data_dir.glob("wind_*.nc"))

    if not nc_files:
        raise FileNotFoundError(f"No wind NetCDF files found in {data_dir}")

    ds = xr.open_dataset(nc_files[0])
    logger.info(
        "Loaded wind dataset: %s, shape time=%d, levels=%d, lat=%d, lon=%d",
        nc_files[0].name,
        ds.sizes.get("time", 0),
        ds.sizes.get("pressure_level", 0),
        ds.sizes.get("latitude", 0),
        ds.sizes.get("longitude", 0),
    )
    return ds


def ensure_uv_components(ds: xr.Dataset) -> xr.Dataset:
    """Ensure u_wind and v_wind exist in the dataset.

    If only wind_speed and wind_direction are present, compute u/v.
    """
    if "u_wind" in ds and "v_wind" in ds:
        logger.info("u_wind and v_wind already present")
        return ds

    if "wind_speed" in ds and "wind_direction" in ds:
        logger.info("Computing u/v from wind_speed and wind_direction")
        wind_dir_rad = np.radians(ds["wind_direction"])
        ds["u_wind"] = -ds["wind_speed"] * np.sin(wind_dir_rad)
        ds["v_wind"] = -ds["wind_speed"] * np.cos(wind_dir_rad)
        return ds

    raise ValueError(
        "Dataset must contain either (u_wind, v_wind) or (wind_speed, wind_direction)"
    )


def process_wind():
    """Process wind data and save to cache."""
    ds = load_wind_dataset()
    ds = ensure_uv_components(ds)

    output_path = CACHE_DIR / "wind_processed.nc"
    ds.to_netcdf(output_path)
    logger.info("Saved processed wind data to %s", output_path)

    # Log summary statistics
    for var in ["u_wind", "v_wind"]:
        if var in ds:
            vals = ds[var].values
            logger.info(
                "%s: mean=%.2f, std=%.2f, range=[%.2f, %.2f]",
                var, np.nanmean(vals), np.nanstd(vals),
                np.nanmin(vals), np.nanmax(vals),
            )

    return ds


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    process_wind()
