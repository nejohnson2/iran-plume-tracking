# Iran Smoke Monitoring: Satellite Smoke Visualization & Plume Tracking

Satellite-based monitoring and visualization of smoke from oil infrastructure fires during the 2026 Iran conflict. The project combines true-color satellite imagery, UV aerosol detection, wind-driven plume modeling, and high-resolution optical imagery to visually track smoke as it spreads across Iran and neighboring countries.

## How Smoke Is Tracked

### 1. True-Color Satellite Imagery (NASA GIBS)

Daily MODIS and VIIRS corrected-reflectance imagery is loaded on-demand from NASA's Global Imagery Browse Services (GIBS). These tiles show smoke plumes as they appear from space — dark grey-brown columns and haze spreading downwind from burning facilities. The dashboard animates these tiles day by day so you can watch smoke appear and drift across the region.

Three satellite layers are available:
- **VIIRS SNPP** (default) — 375m resolution, afternoon overpass
- **MODIS Terra** — 250m resolution, morning overpass
- **MODIS Aqua** — 250m resolution, afternoon overpass

Tiles are fetched live from NASA's CDN (no local storage required) using the EPSG:3857 WMTS endpoint.

### 2. Lagrangian Forward Plume Trajectories

Smoke transport is modeled by releasing virtual particles at each of 17 known oil infrastructure sites at conflict onset (2026-02-28 12:00 UTC) and advecting them forward using interpolated wind fields from Open-Meteo.

**How it works:**
- For each site, a particle is released at three atmospheric pressure levels: **925 hPa** (boundary layer, ~750m), **850 hPa** (lower troposphere, ~1500m), and **700 hPa** (mid-troposphere, ~3000m). These levels capture how smoke behaves at different altitudes — low-level smoke stays concentrated and follows surface winds, while lofted smoke can travel much farther.
- Each particle is advected forward for **72 hours** using **1-hour timesteps** via Euler forward integration:
  ```
  Δlat = v_wind × Δt / R_earth
  Δlon = u_wind × Δt / (R_earth × cos(lat))
  ```
  where `u_wind` and `v_wind` are eastward and northward wind components interpolated in space and time using `scipy.RegularGridInterpolator`.
- The result is 3,723 trajectory points across 17 sites × 3 pressure levels × 73 timesteps, saved as a GeoParquet file.

**Infrastructure sites tracked** (from [config/regions.py](config/regions.py)):

| Type | Sites |
|------|-------|
| Refineries (7) | Tehran (Shahr-e Rey), Abadan, Isfahan, Bandar Abbas, Tabriz, Arak, Kermanshah, Shiraz |
| Petrochemical (3) | Pardis, Bushehr, Mahshahr |
| Export terminals (2) | Kharg Island, Lavan Island |
| Oil fields (3) | Gachsaran, Ahvaz, Marun |
| Storage (1) | Tehran Oil Depot (Yaftabad) |

### 3. TROPOMI UV Aerosol Index

Sentinel-5P TROPOMI Aerosol Index (AER_AI at 354/388 nm) detects UV-absorbing aerosols — primarily smoke from oil fires. TROPOMI L2 swath data (208 files, ~22 GB) is gridded to 0.05° resolution over Iran, then a z-score anomaly is computed against the pre-conflict baseline (Feb 1–27) to highlight where smoke is abnormally thick during the conflict period.

### 4. Sentinel-2 Optical Imagery

10m-resolution before/after imagery at four priority sites (Tehran Refinery, Abadan Refinery, Isfahan Refinery, Kharg Island Terminal) shows facility damage and burn scars in detail.

## Data Sources

| Source | Purpose | Resolution | Access |
|--------|---------|------------|--------|
| NASA GIBS (VIIRS/MODIS) | True-color smoke imagery | 250–375m | Free (on-demand, no account) |
| Sentinel-5P TROPOMI | UV Aerosol Index (smoke detection) | ~5.5km | Free (CDSE account) |
| Sentinel-2 L2A | Optical before/after at facilities | 10m | Free (CDSE account) |
| Open-Meteo | Wind fields for plume trajectory modeling | ~25km | Free (no account) |

## Setup

### 1. Create virtual environment
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure credentials
```bash
cp .env.example .env
# Edit .env with your Copernicus Data Space credentials (for Sentinel-2 downloads)
```

NASA GIBS and Open-Meteo require no credentials.

## Usage

### Full pipeline
```bash
make all          # Download → Process → Analyze → Visualize
```

### Individual stages
```bash
make download     # Download wind data (GIBS imagery loads on-demand)
make process      # Grid TROPOMI AER_AI, process wind fields, create S2 composites
make analyze      # Run plume trajectories + aerosol anomaly detection
make visualize    # Generate static plume trajectory maps and S2 panels
make dashboard    # Launch interactive Streamlit dashboard
```

### Dev mode (skip downloads, use cached data)
```bash
make dev
```

## Dashboard

The Streamlit dashboard has four pages:

1. **Smoke Overview** — Animated day-by-day NASA GIBS satellite imagery with play/pause controls, date slider, and infrastructure site markers. This is the centerpiece — you can watch smoke plumes appear and spread.
2. **Smoke Tracking** — Plume trajectory polylines overlaid on GIBS imagery, colored by pressure level. Filter by site or altitude. Includes displacement analysis showing how far smoke traveled from each facility.
3. **Site Detail** — Sentinel-2 10m before/after comparison at four priority facilities showing burn scars and structural damage.
4. **Aerosol Analysis** — TROPOMI Aerosol Index anomaly maps and time series comparing baseline vs. conflict periods.

## Pipeline Architecture

```
1. Acquire     Wind fields (Open-Meteo) + GIBS tiles (on-demand, no download)
                 ↓
2. Process     Grid TROPOMI AER_AI (L2→L3), process wind NetCDF, create S2 RGB composites
                 ↓
3. Analyze     Lagrangian plume trajectories (17 sites × 3 levels × 72h)
               Aerosol anomaly detection (z-score vs. baseline)
                 ↓
4. Visualize   Static: plume trajectory maps, S2 before/after panels
               Interactive: Streamlit dashboard with animated GIBS imagery
```

## Key Dates
- **Baseline period**: Feb 1–27, 2026
- **Conflict onset**: Feb 28, 2026
- **Analysis window**: Feb 28 – Mar 11, 2026

## Project Structure
```
config/             Central configuration and 17 infrastructure site definitions
src/acquire/        Data acquisition (wind download, GIBS tile URL builder)
src/process/        TROPOMI gridding, wind field processing, S2 RGB composites
src/analyze/        Plume trajectory model, aerosol anomaly detection
src/utils/          Shared geo and I/O utilities
viz/static/         Static matplotlib/cartopy figure generation
viz/dashboard/      Streamlit interactive dashboard (4 pages)
data/               Raw satellite data (gitignored)
outputs/            Figures, results, cache (gitignored)
```

## Outputs

| File | Description |
|------|-------------|
| `outputs/results/plume_trajectories.parquet` | 3,723 trajectory points (17 sites, 3 levels, 72h) |
| `outputs/results/tropomi_l2__aer_ai_timeseries.csv` | Daily mean Aerosol Index over Iran |
| `outputs/cache/tropomi_l2__aer_ai_gridded.nc` | Gridded AER_AI at 0.05° (39 days) |
| `outputs/cache/tropomi_l2__aer_ai_anomaly.nc` | Z-score anomaly for 12 conflict days |
| `outputs/cache/wind_processed.nc` | Processed wind fields (5 pressure levels) |
| `outputs/figures/plume_trajectories.png` | All trajectories colored by pressure level |
| `outputs/figures/plume_by_site.png` | Per-site trajectory panels |
