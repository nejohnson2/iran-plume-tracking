"""Grid Sentinel-5P TROPOMI L2 swath data onto a regular lat/lon grid.

Attempts to use HARP (ESA Atmospheric Toolbox) for L2→L3 gridding.
Falls back to scipy-based regridding if HARP is unavailable.

Usage:
    python -m src.process.tropomi_grid
"""

import logging
import re
import zipfile
from pathlib import Path

import numpy as np
import xarray as xr
from tqdm import tqdm

from config.settings import (
    CACHE_DIR,
    IRAN_BBOX,
    S5P_DATA_DIR,
    TROPOMI_GRID_RESOLUTION,
    TROPOMI_QA_THRESHOLD,
)

logger = logging.getLogger(__name__)

# HARP operations for AER_AI
HARP_OPERATIONS = {
    "L2__AER_AI": (
        "absorbing_aerosol_index_validity>{qa_threshold};"
        "derive(datetime_start {{time}});"
        "derive(latitude {{latitude}});"
        "derive(longitude {{longitude}});"
        "latitude>{south};latitude<{north};"
        "longitude>{west};longitude<{east};"
        "bin_spatial({nlat},{south},{res},{nlon},{west},{res})"
    ),
}

# Variable names for scipy fallback
PRODUCT_VARIABLES = {
    "L2__AER_AI": {
        "group": "PRODUCT",
        "variable": "aerosol_index_354_388",
        "qa_variable": "qa_value",
    },
}


def _check_harp_available() -> bool:
    """Check if HARP is installed and importable."""
    try:
        import harp
        return True
    except ImportError:
        return False


def _grid_params() -> dict:
    """Compute gridding parameters from config."""
    res = TROPOMI_GRID_RESOLUTION
    nlat = int((IRAN_BBOX["north"] - IRAN_BBOX["south"]) / res)
    nlon = int((IRAN_BBOX["east"] - IRAN_BBOX["west"]) / res)
    return {
        "res": res,
        "nlat": nlat,
        "nlon": nlon,
        "south": IRAN_BBOX["south"],
        "north": IRAN_BBOX["north"],
        "west": IRAN_BBOX["west"],
        "east": IRAN_BBOX["east"],
        "qa_threshold": int(TROPOMI_QA_THRESHOLD * 100),
    }


def _find_nc_in_zip(zip_path: Path) -> Path | None:
    """Extract NetCDF file from a TROPOMI zip archive.

    CDSE sometimes returns raw NetCDF files with .zip extension.
    Handles both true zip archives and misnamed NetCDF files.
    """
    extract_dir = zip_path.parent / zip_path.stem
    if extract_dir.exists():
        nc_files = list(extract_dir.rglob("*.nc"))
        if nc_files:
            return nc_files[0]

    # Try as a real zip first
    if zipfile.is_zipfile(zip_path):
        try:
            with zipfile.ZipFile(zip_path) as zf:
                nc_names = [n for n in zf.namelist() if n.endswith(".nc")]
                if nc_names:
                    zf.extractall(extract_dir)
                    return extract_dir / nc_names[0]
        except Exception as e:
            logger.warning("Failed to extract %s: %s", zip_path.name, e)
            return None

    # Not a zip — CDSE returned raw NetCDF with .zip extension
    # Rename to .nc and return
    nc_path = zip_path.with_suffix("")  # strip .zip → leaves .nc
    if not nc_path.suffix == ".nc":
        nc_path = zip_path.with_suffix(".nc")
    if not nc_path.exists():
        zip_path.rename(nc_path)
    return nc_path


def grid_with_harp(nc_path: Path, product_type: str) -> xr.Dataset | None:
    """Grid a single TROPOMI L2 file using HARP."""
    import harp

    ops_template = HARP_OPERATIONS.get(product_type)
    if not ops_template:
        logger.warning("No HARP operations defined for %s", product_type)
        return None

    params = _grid_params()
    operations = ops_template.format(**params)

    try:
        product = harp.import_product(str(nc_path), operations=operations)
        ds = harp.to_xarray(product)
        return ds
    except Exception as e:
        logger.warning("HARP failed for %s: %s", nc_path.name, e)
        return None


def grid_with_scipy(nc_path: Path, product_type: str) -> xr.Dataset | None:
    """Grid a single TROPOMI L2 file using scipy (fallback).

    Simple approach: bin all valid pixels into a regular grid using
    their center coordinates.
    """
    from scipy.stats import binned_statistic_2d

    var_info = PRODUCT_VARIABLES.get(product_type)
    if not var_info:
        logger.warning("No variable info for %s", product_type)
        return None

    try:
        ds_raw = xr.open_dataset(nc_path, group=var_info["group"])

        # Get coordinates
        ds_geo = xr.open_dataset(nc_path, group="PRODUCT/SUPPORT_DATA/GEOLOCATIONS")
        if "latitude" in ds_raw:
            lat = ds_raw["latitude"].values.flatten()
            lon = ds_raw["longitude"].values.flatten()
        elif "latitude" in ds_geo:
            lat = ds_geo["latitude"].values.flatten()
            lon = ds_geo["longitude"].values.flatten()
        else:
            logger.warning("Cannot find coordinates in %s", nc_path.name)
            return None

        # Get variable and QA
        var_data = ds_raw[var_info["variable"]].values.flatten()
        qa_data = ds_raw[var_info["qa_variable"]].values.flatten() if var_info["qa_variable"] in ds_raw else np.ones_like(var_data)

        ds_raw.close()
        ds_geo.close()

        # Quality filter
        valid = (qa_data >= TROPOMI_QA_THRESHOLD) & np.isfinite(var_data) & np.isfinite(lat)
        lat = lat[valid]
        lon = lon[valid]
        var_data = var_data[valid]

        if len(var_data) == 0:
            return None

        # Bin onto regular grid
        params = _grid_params()
        lat_edges = np.linspace(params["south"], params["north"], params["nlat"] + 1)
        lon_edges = np.linspace(params["west"], params["east"], params["nlon"] + 1)

        result = binned_statistic_2d(
            lat, lon, var_data,
            statistic="mean",
            bins=[lat_edges, lon_edges],
        )

        lat_centers = (lat_edges[:-1] + lat_edges[1:]) / 2
        lon_centers = (lon_edges[:-1] + lon_edges[1:]) / 2

        ds_gridded = xr.Dataset({
            var_info["variable"]: xr.DataArray(
                result.statistic,
                dims=["latitude", "longitude"],
                coords={"latitude": lat_centers, "longitude": lon_centers},
            )
        })

        return ds_gridded

    except Exception as e:
        logger.warning("Scipy gridding failed for %s: %s", nc_path.name, e)
        return None


def grid_product_type(product_type: str, use_harp: bool = True) -> xr.Dataset | None:
    """Grid all files for a given TROPOMI product type into a daily composite.

    Returns an xarray Dataset with dimensions (time, latitude, longitude).
    """
    # Find product directory
    product_dir_name = product_type.strip("_")
    product_dir = S5P_DATA_DIR / product_dir_name

    if not product_dir.exists():
        logger.warning("No data directory for %s at %s", product_type, product_dir)
        return None

    # Find zip files or nc files
    zip_files = sorted(product_dir.glob("*.zip"))
    nc_files = sorted(product_dir.rglob("*.nc"))

    if not zip_files and not nc_files:
        logger.warning("No data files found for %s", product_type)
        return None

    grid_func = grid_with_harp if (use_harp and _check_harp_available()) else grid_with_scipy
    grid_method = "HARP" if (use_harp and _check_harp_available()) else "scipy"
    logger.info("Gridding %s using %s (%d files)", product_type, grid_method, len(zip_files) + len(nc_files))

    daily_grids = {}  # date_str → list of gridded datasets

    def _extract_date(filename: str) -> str | None:
        """Extract YYYYMMDD from S5P filename using regex."""
        m = re.search(r"(\d{8})T\d{6}", filename)
        return m.group(1) if m else None

    # Process zip files
    for zf in tqdm(zip_files, desc=f"Gridding {product_type}"):
        nc_path = _find_nc_in_zip(zf)
        if nc_path is None:
            continue

        ds = grid_func(nc_path, product_type)
        if ds is not None:
            date_str = _extract_date(zf.name)
            if date_str:
                daily_grids.setdefault(date_str, []).append(ds)

    # Process standalone nc files
    for nc in tqdm(nc_files, desc=f"Gridding {product_type} (nc)"):
        ds = grid_func(nc, product_type)
        if ds is not None:
            date_str = _extract_date(nc.name)
            if date_str:
                daily_grids.setdefault(date_str, []).append(ds)

    if not daily_grids:
        logger.warning("No successful grids for %s", product_type)
        return None

    # Merge orbits per day (mean of overlapping pixels)
    daily_datasets = []
    for date_str in sorted(daily_grids.keys()):
        grids = daily_grids[date_str]
        if len(grids) == 1:
            merged = grids[0]
        else:
            merged = xr.concat(grids, dim="orbit").mean(dim="orbit", skipna=True)

        merged = merged.expand_dims(time=[np.datetime64(f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}")])
        daily_datasets.append(merged)

    ds_combined = xr.concat(daily_datasets, dim="time")
    ds_combined.attrs["product_type"] = product_type
    ds_combined.attrs["grid_resolution"] = TROPOMI_GRID_RESOLUTION
    ds_combined.attrs["gridding_method"] = grid_method

    return ds_combined


def grid_tropomi_aerosol():
    """Grid TROPOMI Aerosol Index data and save to cache."""
    use_harp = _check_harp_available()
    if use_harp:
        logger.info("HARP is available — using HARP for gridding")
    else:
        logger.info("HARP not available — using scipy fallback for gridding")

    product_type = "L2__AER_AI"
    logger.info("Processing %s...", product_type)
    ds = grid_product_type(product_type, use_harp=use_harp)

    if ds is not None:
        output_path = CACHE_DIR / f"tropomi_{product_type.strip('_').lower()}_gridded.nc"
        ds.to_netcdf(output_path)
        logger.info(
            "Saved %s: %d days, shape=%s to %s",
            product_type, ds.sizes["time"], dict(ds.sizes), output_path,
        )
    else:
        logger.warning("No gridded data produced for %s", product_type)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    grid_tropomi_aerosol()
