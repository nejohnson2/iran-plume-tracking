"""File I/O and caching utilities."""

import json
import logging
from pathlib import Path

import pandas as pd
import geopandas as gpd

logger = logging.getLogger(__name__)


def ensure_dir(path: Path) -> Path:
    """Create directory if it doesn't exist, return the path."""
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_geodataframe(gdf: gpd.GeoDataFrame, path: Path, driver: str = "Parquet"):
    """Save GeoDataFrame to file. Supports Parquet and GeoJSON."""
    ensure_dir(path.parent)
    if driver == "Parquet":
        gdf.to_parquet(path)
        logger.info("Saved GeoDataFrame to %s (%d rows)", path, len(gdf))
    elif driver == "GeoJSON":
        gdf.to_file(path, driver="GeoJSON")
        logger.info("Saved GeoDataFrame to %s (%d rows)", path, len(gdf))
    else:
        raise ValueError(f"Unsupported driver: {driver}")


def load_geodataframe(path: Path) -> gpd.GeoDataFrame:
    """Load GeoDataFrame from Parquet or GeoJSON."""
    if path.suffix == ".parquet":
        return gpd.read_parquet(path)
    elif path.suffix in (".geojson", ".json"):
        return gpd.read_file(path)
    else:
        raise ValueError(f"Unsupported file format: {path.suffix}")


def save_json(data: dict, path: Path):
    """Save dict as JSON."""
    ensure_dir(path.parent)
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=str)
    logger.info("Saved JSON to %s", path)


def load_json(path: Path) -> dict:
    """Load JSON file as dict."""
    with open(path) as f:
        return json.load(f)
