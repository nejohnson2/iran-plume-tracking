"""Common geospatial utility functions."""

import numpy as np
from shapely.geometry import Point

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points in km."""
    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def bbox_to_polygon(bbox: dict):
    """Convert bbox dict {west, south, east, north} to shapely Polygon."""
    from shapely.geometry import box
    return box(bbox["west"], bbox["south"], bbox["east"], bbox["north"])


def buffer_point_deg(lat: float, lon: float, buffer_deg: float):
    """Create a circular buffer around a point (in degrees)."""
    return Point(lon, lat).buffer(buffer_deg)


def deg_to_km(deg: float, lat: float = 32.0) -> float:
    """Approximate conversion from degrees to km at a given latitude."""
    km_per_deg_lat = 111.32
    km_per_deg_lon = 111.32 * np.cos(np.radians(lat))
    return deg * (km_per_deg_lat + km_per_deg_lon) / 2
