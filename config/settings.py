"""Central configuration for the Oil Fires in Iran monitoring project."""

import os
from pathlib import Path
from datetime import date

from dotenv import load_dotenv

load_dotenv()

# --- Project paths ---
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
FIGURES_DIR = OUTPUT_DIR / "figures"
RESULTS_DIR = OUTPUT_DIR / "results"
CACHE_DIR = OUTPUT_DIR / "cache"

# Raw data subdirectories
S5P_DATA_DIR = DATA_DIR / "sentinel5p"
S2_DATA_DIR = DATA_DIR / "sentinel2"
WIND_DATA_DIR = DATA_DIR / "wind"

# Ensure output directories exist
for d in [FIGURES_DIR, RESULTS_DIR, CACHE_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# --- Temporal configuration ---
BASELINE_START = date(2026, 2, 1)
BASELINE_END = date(2026, 2, 27)
CONFLICT_START = date(2026, 2, 28)
ANALYSIS_END = date(2026, 3, 11)  # Update as conflict continues

# --- Spatial configuration ---
# Iran bounding box [west, south, east, north]
IRAN_BBOX = {
    "west": 44.0,
    "south": 24.0,
    "east": 63.5,
    "north": 40.0,
}

# --- NASA GIBS (satellite true-color imagery) ---
GIBS_WMTS_URL = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best"
GIBS_LAYERS = {
    "VIIRS_SNPP": "VIIRS_SNPP_CorrectedReflectance_TrueColor",
    "MODIS_Terra": "MODIS_Terra_CorrectedReflectance_TrueColor",
    "MODIS_Aqua": "MODIS_Aqua_CorrectedReflectance_TrueColor",
}
GIBS_DEFAULT_LAYER = "VIIRS_SNPP"

# --- TROPOMI / Sentinel-5P configuration (AER_AI only) ---
TROPOMI_GRID_RESOLUTION = 0.05  # degrees
TROPOMI_PRODUCTS = ["L2__AER_AI"]
TROPOMI_QA_THRESHOLD = 0.75  # quality assurance minimum

# --- Sentinel-2 configuration ---
S2_CLOUD_COVER_MAX = 20  # percent

# --- Wind / plume trajectory configuration ---
WIND_PRESSURE_LEVELS = [1000, 925, 850, 700, 500]  # hPa
PLUME_TRAJECTORY_HOURS = 72  # forward trajectory duration
PLUME_TIMESTEP_HOURS = 1  # advection timestep

# --- Anomaly detection ---
ANOMALY_ZSCORE_THRESHOLD = 2.0

# --- Copernicus Data Space Ecosystem ---
CDSE_USERNAME = os.getenv("CDSE_USERNAME", "")
CDSE_PASSWORD = os.getenv("CDSE_PASSWORD", "")

# --- Logging ---
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
