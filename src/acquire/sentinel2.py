"""Download Sentinel-2 L2A imagery from Copernicus Data Space.

Targets specific oil infrastructure sites for before/after comparison.

Usage:
    python -m src.acquire.sentinel2
"""

import logging
import time
from pathlib import Path

import requests
from tqdm import tqdm

from config.regions import OIL_INFRASTRUCTURE, S2_TARGET_SITES
from config.settings import (
    ANALYSIS_END,
    BASELINE_START,
    CDSE_PASSWORD,
    CDSE_USERNAME,
    S2_CLOUD_COVER_MAX,
    S2_DATA_DIR,
)

logger = logging.getLogger(__name__)

CDSE_CATALOGUE_URL = "https://catalogue.dataspace.copernicus.eu/odata/v1"
CDSE_DOWNLOAD_URL = "https://download.dataspace.copernicus.eu/odata/v1"
CDSE_TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"


def _get_cdse_token() -> str:
    """Obtain CDSE access token."""
    if not CDSE_USERNAME or not CDSE_PASSWORD:
        raise ValueError(
            "CDSE credentials required. Register at https://dataspace.copernicus.eu/ "
            "and set CDSE_USERNAME and CDSE_PASSWORD in .env"
        )

    response = requests.post(
        CDSE_TOKEN_URL,
        data={
            "client_id": "cdse-public",
            "username": CDSE_USERNAME,
            "password": CDSE_PASSWORD,
            "grant_type": "password",
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["access_token"]


def search_sentinel2(
    lat: float,
    lon: float,
    start_date: str,
    end_date: str,
    cloud_cover_max: int = None,
    buffer_deg: float = 0.1,
) -> list[dict]:
    """Search for Sentinel-2 L2A scenes covering a point.

    Args:
        lat, lon: Center point
        start_date, end_date: Date range
        cloud_cover_max: Maximum cloud cover percentage
        buffer_deg: Buffer around point for intersection

    Returns:
        List of product metadata dicts, sorted by cloud cover
    """
    cloud_cover_max = cloud_cover_max or S2_CLOUD_COVER_MAX

    # Small polygon around the point
    w, s, e, n = lon - buffer_deg, lat - buffer_deg, lon + buffer_deg, lat + buffer_deg
    footprint = (
        f"OData.CSC.Intersects(area=geography'SRID=4326;POLYGON(("
        f"{w} {s},{e} {s},{e} {n},{w} {n},{w} {s}"
        f"))')"
    )

    filter_str = (
        f"Collection/Name eq 'SENTINEL-2' and "
        f"contains(Name,'L2A') and "
        f"ContentDate/Start gt {start_date}T00:00:00.000Z and "
        f"ContentDate/Start lt {end_date}T23:59:59.999Z and "
        f"Attributes/OData.CSC.DoubleAttribute/any(att:att/Name eq 'cloudCover' and att/Value lt {cloud_cover_max}) and "
        f"{footprint}"
    )

    response = requests.get(
        f"{CDSE_CATALOGUE_URL}/Products",
        params={
            "$filter": filter_str,
            "$orderby": "ContentDate/Start desc",
            "$top": 20,
        },
        timeout=60,
    )
    response.raise_for_status()
    products = response.json().get("value", [])

    logger.info(
        "Found %d S2 scenes for (%.2f, %.2f) from %s to %s (cloud<%d%%)",
        len(products), lat, lon, start_date, end_date, cloud_cover_max,
    )
    return products


def download_product(product: dict, token: str, output_dir: Path) -> Path | None:
    """Download a Sentinel-2 product from CDSE."""
    product_id = product["Id"]
    product_name = product["Name"]
    output_path = output_dir / f"{product_name}.zip"

    if output_path.exists():
        logger.info("Already downloaded: %s", product_name)
        return output_path

    url = f"{CDSE_DOWNLOAD_URL}/Products({product_id})/$value"
    headers = {"Authorization": f"Bearer {token}"}

    for attempt in range(3):
        try:
            response = requests.get(url, headers=headers, stream=True, timeout=600)
            response.raise_for_status()

            total_size = int(response.headers.get("content-length", 0))
            with open(output_path, "wb") as f:
                with tqdm(
                    total=total_size, unit="B", unit_scale=True,
                    desc=product_name[:40], leave=False,
                ) as pbar:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)
                        pbar.update(len(chunk))

            logger.info("Downloaded: %s (%.1f MB)", product_name, output_path.stat().st_size / 1e6)
            return output_path

        except Exception as e:
            logger.warning("Attempt %d failed: %s", attempt + 1, e)
            if output_path.exists():
                output_path.unlink()
            if attempt < 2:
                time.sleep(5 * (attempt + 1))

    return None


def download_sentinel2_for_sites():
    """Download pre/post Sentinel-2 scenes for target sites."""
    # Get target site coordinates
    target_sites = [
        s for s in OIL_INFRASTRUCTURE if s["name"] in S2_TARGET_SITES
    ]

    if not target_sites:
        logger.warning("No target sites matched S2_TARGET_SITES")
        return

    token = _get_cdse_token()
    from config.settings import BASELINE_START, BASELINE_END, CONFLICT_START

    for site in target_sites:
        site_dir = S2_DATA_DIR / site["name"].replace(" ", "_").replace("(", "").replace(")", "")
        site_dir.mkdir(parents=True, exist_ok=True)

        # Search for pre-conflict scenes
        logger.info("Searching pre-conflict S2 for %s...", site["name"])
        pre_scenes = search_sentinel2(
            site["lat"], site["lon"],
            str(BASELINE_START), str(BASELINE_END),
        )

        # Search for conflict-period scenes
        logger.info("Searching conflict-period S2 for %s...", site["name"])
        post_scenes = search_sentinel2(
            site["lat"], site["lon"],
            str(CONFLICT_START), str(ANALYSIS_END),
        )

        # Download best (lowest cloud) pre and post scenes
        for label, scenes in [("pre", pre_scenes), ("post", post_scenes)]:
            if not scenes:
                logger.warning("No %s scenes found for %s", label, site["name"])
                continue

            # Download top 2 scenes
            for scene in scenes[:2]:
                download_product(scene, token, site_dir)

        # Refresh token between sites
        try:
            token = _get_cdse_token()
        except Exception:
            pass


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    download_sentinel2_for_sites()
