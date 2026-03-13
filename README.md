# Oil Fires in Iran: Satellite Pollution Monitoring

Satellite-based monitoring of pollution from oil infrastructure fires during the 2026 Iran conflict. Combines thermal fire detections, optical imagery, atmospheric products, and wind-driven plume tracking to quantify environmental impact.

## Data Sources

| Source | Purpose | Resolution | Access |
|--------|---------|------------|--------|
| NASA FIRMS (VIIRS/MODIS) | Active fire detections | 375m / 1km | Free (Earthdata Login) |
| Sentinel-5P TROPOMI | NO2, SO2, CO, Aerosol Index | ~5.5km | Free (CDSE account) |
| Sentinel-2 L2A | Optical before/after imagery | 10m | Free (CDSE account) |
| Open-Meteo | Wind fields for plume tracking | ~25km | Free (no account) |

## Setup

### 1. Create virtual environment
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Register for API access
1. **NASA Earthdata Login**: https://urs.earthdata.nasa.gov/
2. **Copernicus Data Space**: https://dataspace.copernicus.eu/

### 3. Configure credentials
```bash
cp .env.example .env
# Edit .env with your credentials
```

## Usage

### Full pipeline
```bash
make all          # Download → Process → Analyze → Visualize
```

### Individual stages
```bash
make download     # Download all data sources
make process      # Process raw data
make analyze      # Run analysis modules
make visualize    # Generate static figures
make dashboard    # Launch interactive Streamlit dashboard
```

### Dev mode (skip downloads, use cached data)
```bash
make dev
```

## Pipeline Overview

1. **Acquire**: Download FIRMS fire data, TROPOMI atmospheric products, Sentinel-2 imagery, Open-Meteo winds
2. **Process**: Filter fires, grid TROPOMI L2→L3, create Sentinel-2 composites, format wind fields
3. **Analyze**: DBSCAN fire clustering, atmospheric anomaly detection (z-score vs baseline), Lagrangian plume trajectories, time series with changepoint detection
4. **Visualize**: Static matplotlib/cartopy figures + interactive Streamlit dashboard with folium maps

## Key Dates
- **Baseline**: Feb 1–27, 2026
- **Conflict onset**: Feb 28, 2026

## Project Structure
```
config/         Central configuration and site definitions
src/acquire/    Data download modules
src/process/    Data transformation
src/analyze/    Analysis modules
src/utils/      Shared utilities
viz/static/     Static figure generation
viz/dashboard/  Streamlit interactive dashboard
data/           Raw downloads (gitignored)
outputs/        Figures, results, cache (gitignored)
```
