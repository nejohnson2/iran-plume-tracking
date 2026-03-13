"""Process Sentinel-2 imagery: RGB composites and burn scar indices.

Creates true-color composites, false-color (SWIR) composites for
smoke detection, and Normalized Burn Ratio (NBR) maps.

Usage:
    python -m src.process.sentinel2_rgb
"""

import logging
import zipfile
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_bounds

from config.settings import CACHE_DIR, S2_DATA_DIR

logger = logging.getLogger(__name__)

# Sentinel-2 band file patterns (10m and 20m bands)
S2_BANDS = {
    "B02": {"resolution": 10, "name": "Blue"},
    "B03": {"resolution": 10, "name": "Green"},
    "B04": {"resolution": 10, "name": "Red"},
    "B08": {"resolution": 10, "name": "NIR"},
    "B11": {"resolution": 20, "name": "SWIR1"},
    "B12": {"resolution": 20, "name": "SWIR2"},
}


def _find_band_in_safe(safe_dir: Path, band_id: str, resolution: int = None) -> Path | None:
    """Find a specific band file within a Sentinel-2 SAFE directory."""
    resolution = resolution or S2_BANDS.get(band_id, {}).get("resolution", 10)
    pattern = f"*_{band_id}_{resolution}m.jp2"
    matches = list(safe_dir.rglob(pattern))
    if not matches:
        # Try alternative naming
        pattern = f"*_{band_id}.jp2"
        matches = list(safe_dir.rglob(pattern))
    return matches[0] if matches else None


def _extract_safe(zip_path: Path) -> Path | None:
    """Extract a Sentinel-2 zip to a SAFE directory."""
    extract_dir = zip_path.parent / zip_path.stem
    if extract_dir.exists():
        safe_dirs = list(extract_dir.glob("*.SAFE"))
        if safe_dirs:
            return safe_dirs[0]

    try:
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(extract_dir)
        safe_dirs = list(extract_dir.glob("*.SAFE"))
        return safe_dirs[0] if safe_dirs else extract_dir
    except Exception as e:
        logger.warning("Failed to extract %s: %s", zip_path.name, e)
        return None


def _read_band(band_path: Path, target_shape: tuple = None) -> np.ndarray:
    """Read a Sentinel-2 band and optionally resize to target shape."""
    with rasterio.open(band_path) as src:
        data = src.read(1).astype(np.float32)
        profile = dict(src.profile)

    if target_shape and data.shape != target_shape:
        from scipy.ndimage import zoom
        zoom_factors = (target_shape[0] / data.shape[0], target_shape[1] / data.shape[1])
        data = zoom(data, zoom_factors, order=1)

    return data, profile


def create_true_color(safe_dir: Path, output_path: Path = None) -> Path | None:
    """Create a true-color RGB composite (B04, B03, B02) with contrast stretch."""
    b04_path = _find_band_in_safe(safe_dir, "B04")
    b03_path = _find_band_in_safe(safe_dir, "B03")
    b02_path = _find_band_in_safe(safe_dir, "B02")

    if not all([b04_path, b03_path, b02_path]):
        logger.warning("Missing RGB bands in %s", safe_dir.name)
        return None

    red, profile = _read_band(b04_path)
    green, _ = _read_band(b03_path)
    blue, _ = _read_band(b02_path)

    # Scale reflectance (S2 L2A values are typically 0-10000)
    scale = 10000.0
    red = np.clip(red / scale, 0, 1)
    green = np.clip(green / scale, 0, 1)
    blue = np.clip(blue / scale, 0, 1)

    # Histogram stretch for better contrast
    for band in [red, green, blue]:
        p2, p98 = np.percentile(band[band > 0], [2, 98])
        band[:] = np.clip((band - p2) / (p98 - p2), 0, 1)

    # Stack into RGB
    rgb = np.stack([red, green, blue])

    output_path = output_path or CACHE_DIR / f"s2_rgb_{safe_dir.name}.tif"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    profile.update(count=3, dtype="float32", driver="GTiff")
    with rasterio.open(output_path, "w", **profile) as dst:
        dst.write(rgb)

    logger.info("Saved true-color composite to %s", output_path)
    return output_path


def compute_nbr(safe_dir: Path, output_path: Path = None) -> Path | None:
    """Compute Normalized Burn Ratio: NBR = (B08 - B12) / (B08 + B12)."""
    b08_path = _find_band_in_safe(safe_dir, "B08", resolution=10)
    b12_path = _find_band_in_safe(safe_dir, "B12", resolution=20)

    if not b08_path or not b12_path:
        logger.warning("Missing NIR/SWIR bands in %s", safe_dir.name)
        return None

    nir, profile = _read_band(b08_path)
    swir2, _ = _read_band(b12_path, target_shape=nir.shape)

    # Compute NBR
    denominator = nir + swir2
    nbr = np.where(denominator > 0, (nir - swir2) / denominator, 0)

    output_path = output_path or CACHE_DIR / f"s2_nbr_{safe_dir.name}.tif"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    profile.update(count=1, dtype="float32", driver="GTiff")
    with rasterio.open(output_path, "w", **profile) as dst:
        dst.write(nbr[np.newaxis, :, :])

    logger.info("Saved NBR to %s", output_path)
    return output_path


def compute_delta_nbr(pre_nbr_path: Path, post_nbr_path: Path, output_path: Path = None) -> Path | None:
    """Compute delta-NBR (pre - post) for burn scar mapping.

    Positive values indicate burn damage.
    """
    with rasterio.open(pre_nbr_path) as src:
        pre_nbr = src.read(1)
        profile = dict(src.profile)

    with rasterio.open(post_nbr_path) as src:
        post_nbr = src.read(1)

    # Resize if needed
    if pre_nbr.shape != post_nbr.shape:
        from scipy.ndimage import zoom
        zoom_factors = (pre_nbr.shape[0] / post_nbr.shape[0], pre_nbr.shape[1] / post_nbr.shape[1])
        post_nbr = zoom(post_nbr, zoom_factors, order=1)

    delta_nbr = pre_nbr - post_nbr

    output_path = output_path or CACHE_DIR / "s2_delta_nbr.tif"
    with rasterio.open(output_path, "w", **profile) as dst:
        dst.write(delta_nbr[np.newaxis, :, :])

    logger.info("Saved delta-NBR to %s", output_path)
    return output_path


def process_all_sentinel2():
    """Process all downloaded Sentinel-2 imagery."""
    if not S2_DATA_DIR.exists():
        logger.warning("No Sentinel-2 data directory at %s", S2_DATA_DIR)
        return

    site_dirs = [d for d in S2_DATA_DIR.iterdir() if d.is_dir()]
    if not site_dirs:
        logger.warning("No site directories found in %s", S2_DATA_DIR)
        return

    for site_dir in site_dirs:
        logger.info("Processing Sentinel-2 for site: %s", site_dir.name)

        zip_files = sorted(site_dir.glob("*.zip"))
        if not zip_files:
            continue

        nbr_paths = []
        for zf in zip_files:
            safe_dir = _extract_safe(zf)
            if safe_dir is None:
                continue

            # Create true-color composite
            create_true_color(safe_dir)

            # Compute NBR
            nbr_path = compute_nbr(safe_dir)
            if nbr_path:
                nbr_paths.append(nbr_path)

        # Compute delta-NBR if we have pre and post
        if len(nbr_paths) >= 2:
            compute_delta_nbr(nbr_paths[0], nbr_paths[-1])


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    process_all_sentinel2()
