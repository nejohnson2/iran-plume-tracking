"""Aerosol Index anomaly detection from TROPOMI.

Computes pixel-wise anomalies by comparing conflict-period aerosol
levels against the pre-conflict baseline. Uses z-score method.

Usage:
    python -m src.analyze.anomaly
"""

import logging

import numpy as np
import pandas as pd
import xarray as xr

from config.settings import (
    ANOMALY_ZSCORE_THRESHOLD,
    BASELINE_END,
    BASELINE_START,
    CACHE_DIR,
    CONFLICT_START,
    ANALYSIS_END,
    RESULTS_DIR,
)

logger = logging.getLogger(__name__)

# Aerosol Index product key and variable name
AEROSOL_PRODUCT_KEY = "l2__aer_ai"
AEROSOL_VARIABLE = "aerosol_index_354_388"


def compute_baseline_stats(ds: xr.Dataset, variable: str) -> tuple[xr.DataArray, xr.DataArray]:
    """Compute pixel-wise mean and std during baseline period.

    Returns:
        Tuple of (baseline_mean, baseline_std) as DataArrays
    """
    baseline = ds.sel(time=slice(str(BASELINE_START), str(BASELINE_END)))

    if baseline.sizes["time"] == 0:
        logger.warning("No baseline data found for period %s to %s", BASELINE_START, BASELINE_END)
        return None, None

    baseline_mean = baseline[variable].mean(dim="time", skipna=True)
    baseline_std = baseline[variable].std(dim="time", skipna=True)

    # Replace zero std with NaN to avoid division by zero
    baseline_std = baseline_std.where(baseline_std > 0)

    logger.info(
        "Baseline stats (%d days): mean range [%.2e, %.2e], std range [%.2e, %.2e]",
        baseline.sizes["time"],
        float(baseline_mean.min()), float(baseline_mean.max()),
        float(baseline_std.min(skipna=True)), float(baseline_std.max(skipna=True)),
    )

    return baseline_mean, baseline_std


def compute_anomaly_maps(
    ds: xr.Dataset,
    variable: str,
    baseline_mean: xr.DataArray,
    baseline_std: xr.DataArray,
) -> xr.Dataset:
    """Compute z-score anomaly maps for the conflict period.

    Args:
        ds: Full time-series dataset
        variable: Variable name to analyze
        baseline_mean: Pixel-wise baseline mean
        baseline_std: Pixel-wise baseline std

    Returns:
        Dataset with anomaly variables for each conflict day
    """
    conflict = ds.sel(time=slice(str(CONFLICT_START), str(ANALYSIS_END)))

    if conflict.sizes["time"] == 0:
        logger.warning("No conflict-period data found")
        return None

    # Z-score anomaly
    z_score = (conflict[variable] - baseline_mean) / baseline_std

    # Absolute anomaly (raw difference from baseline mean)
    abs_anomaly = conflict[variable] - baseline_mean

    # Percent change from baseline
    pct_change = (abs_anomaly / baseline_mean) * 100

    anomaly_ds = xr.Dataset({
        f"{variable}_zscore": z_score,
        f"{variable}_anomaly": abs_anomaly,
        f"{variable}_pct_change": pct_change,
        f"{variable}_value": conflict[variable],
        f"{variable}_baseline_mean": baseline_mean,
    })

    # Flag significantly anomalous pixels
    anomaly_ds[f"{variable}_significant"] = (
        np.abs(z_score) > ANOMALY_ZSCORE_THRESHOLD
    ).astype(np.int8)

    logger.info(
        "Anomaly maps: %d conflict days, significant pixels per day: %.1f%%",
        conflict.sizes["time"],
        float(anomaly_ds[f"{variable}_significant"].mean() * 100),
    )

    return anomaly_ds


def compute_regional_timeseries(
    ds: xr.Dataset, variable: str
) -> pd.DataFrame:
    """Compute regional mean time series for a variable over Iran.

    Returns DataFrame with columns: date, mean, median, max, pct_significant
    """
    daily_stats = []

    for t in ds.time.values:
        day_data = ds[variable].sel(time=t)
        valid = day_data.values[np.isfinite(day_data.values)]

        if len(valid) == 0:
            continue

        record = {
            "date": pd.Timestamp(t),
            "mean": float(np.mean(valid)),
            "median": float(np.median(valid)),
            "max": float(np.max(valid)),
            "std": float(np.std(valid)),
            "n_valid_pixels": len(valid),
        }

        # Check for z-score if available
        zscore_var = f"{variable}_zscore"
        if zscore_var in ds:
            zdata = ds[zscore_var].sel(time=t).values
            zvalid = zdata[np.isfinite(zdata)]
            if len(zvalid) > 0:
                record["mean_zscore"] = float(np.mean(zvalid))
                record["max_zscore"] = float(np.max(zvalid))
                record["pct_significant"] = float(
                    (np.abs(zvalid) > ANOMALY_ZSCORE_THRESHOLD).mean() * 100
                )

        daily_stats.append(record)

    return pd.DataFrame(daily_stats)


def analyze_aerosol_anomaly():
    """Run anomaly analysis for TROPOMI Aerosol Index."""
    product_key = AEROSOL_PRODUCT_KEY
    variable = AEROSOL_VARIABLE

    gridded_path = CACHE_DIR / f"tropomi_{product_key}_gridded.nc"

    if not gridded_path.exists():
        logger.error("No gridded AER_AI data at %s", gridded_path)
        return

    logger.info("=== Analyzing Aerosol Index (%s) ===", variable)
    ds = xr.open_dataset(gridded_path)

    # Check if variable exists
    if variable not in ds:
        available = list(ds.data_vars)
        logger.warning(
            "Variable '%s' not found. Available: %s", variable, available,
        )
        if available:
            variable = available[0]
            logger.info("Using '%s' instead", variable)
        else:
            return

    # Compute baseline statistics
    baseline_mean, baseline_std = compute_baseline_stats(ds, variable)
    if baseline_mean is None:
        return

    # Compute anomaly maps
    anomaly_ds = compute_anomaly_maps(ds, variable, baseline_mean, baseline_std)
    if anomaly_ds is not None:
        anomaly_path = CACHE_DIR / f"tropomi_{product_key}_anomaly.nc"
        anomaly_ds.to_netcdf(anomaly_path)
        logger.info("Saved anomaly maps to %s", anomaly_path)

    # Compute full time series (baseline + conflict)
    ts_full = compute_regional_timeseries(ds, variable)
    ts_full["period"] = np.where(
        ts_full["date"] < pd.Timestamp(CONFLICT_START), "baseline", "conflict"
    )

    ts_path = RESULTS_DIR / f"tropomi_{product_key}_timeseries.csv"
    ts_full.to_csv(ts_path, index=False)
    logger.info("Saved time series to %s (%d days)", ts_path, len(ts_full))

    ds.close()
    logger.info("Aerosol Index anomaly analysis complete")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    analyze_aerosol_anomaly()
