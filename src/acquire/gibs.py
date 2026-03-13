"""NASA GIBS tile layer helpers for Folium maps.

Provides functions to build WMTS tile URLs for NASA GIBS (Global Imagery
Browse Services) satellite true-color imagery. Tiles are loaded on-demand
from NASA CDN — no local storage needed.

Usage:
    from src.acquire.gibs import get_gibs_folium_layer
    layer = get_gibs_folium_layer("2026-03-01", "VIIRS_SNPP")
    layer.add_to(folium_map)
"""

import folium

from config.settings import GIBS_DEFAULT_LAYER, GIBS_LAYERS, GIBS_WMTS_URL


def build_gibs_tile_url(layer_key: str, date_str: str) -> str:
    """Build a GIBS WMTS tile URL template for Folium/Leaflet.

    Uses the EPSG:3857 endpoint so Folium works without custom CRS.

    Args:
        layer_key: Key into GIBS_LAYERS (e.g., "VIIRS_SNPP")
        date_str: Date as YYYY-MM-DD

    Returns:
        Tile URL template with {z}/{y}/{x} placeholders
    """
    layer_name = GIBS_LAYERS[layer_key]
    return (
        f"{GIBS_WMTS_URL}/{layer_name}/default/{date_str}"
        f"/GoogleMapsCompatible_Level9/{{z}}/{{y}}/{{x}}.jpg"
    )


def get_gibs_folium_layer(
    date_str: str,
    layer_key: str | None = None,
    overlay: bool = False,
) -> folium.TileLayer:
    """Create a Folium TileLayer for NASA GIBS on a specific date.

    Args:
        date_str: Date as YYYY-MM-DD
        layer_key: Key into GIBS_LAYERS. Defaults to GIBS_DEFAULT_LAYER.
        overlay: If True, add as overlay instead of base layer.

    Returns:
        folium.TileLayer ready to add to a map
    """
    layer_key = layer_key or GIBS_DEFAULT_LAYER
    tile_url = build_gibs_tile_url(layer_key, date_str)

    return folium.TileLayer(
        tiles=tile_url,
        attr="NASA GIBS",
        name=f"{layer_key} ({date_str})",
        overlay=overlay,
        max_zoom=9,
    )
