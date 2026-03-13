# Project Status

## Current State: Smoke-Focused Pivot Complete

The project has been restructured from a fire detection + atmospheric chemistry pipeline to a **smoke visualization and tracking** dashboard.

## What Was Done (2026-03-12)

### Major Changes
- **Deleted ~163 GB** of NO2, SO2, CO data (kept AER_AI, Sentinel-2, wind)
- **Removed 10 fire/chemistry modules** (FIRMS acquisition, fire clustering, NO2/SO2/CO analysis, etc.)
- **Created NASA GIBS integration** (`src/acquire/gibs.py`) for on-demand satellite true-color imagery
- **Simplified TROPOMI pipeline** to Aerosol Index only
- **Modified plume trajectory** to initialize from 17 oil infrastructure sites instead of fire clusters
- **Rebuilt all 4 dashboard pages** around smoke visualization

### Pipeline Status
- `make process` — Works (wind, AER_AI gridding, S2 RGB)
- `make analyze` — Works (plume trajectories from 17 sites, aerosol anomaly)
- `make visualize` — Works (plume plots, S2 panels)
- `make dashboard` — Ready (Streamlit with 4 new pages)

### Dashboard Pages
1. **Smoke Overview** — NASA GIBS true-color satellite imagery with play/pause animation, date slider, infrastructure markers
2. **Smoke Tracking** — Plume trajectories overlaid on GIBS imagery, displacement analysis
3. **Site Detail** — Sentinel-2 before/after at specific facilities
4. **Aerosol Analysis** — TROPOMI Aerosol Index anomaly maps and time series

### Data on Disk
- `data/sentinel5p/L2__AER_AI/` — 22 GB (208 files)
- `data/sentinel2/` — 24 GB (4 sites)
- `data/wind/` — 21 MB
- `data/firms/` — 7.4 MB (unused but tiny)

### Outputs Generated
- `outputs/cache/wind_processed.nc`
- `outputs/cache/tropomi_l2__aer_ai_gridded.nc` (39 days)
- `outputs/cache/tropomi_l2__aer_ai_anomaly.nc` (12 conflict days)
- `outputs/results/tropomi_l2__aer_ai_timeseries.csv`
- `outputs/results/plume_trajectories.parquet` (3,723 points, 17 sites, 3 levels)
- `outputs/figures/plume_trajectories.png`, `plume_by_site.png`

## What's Left
- **Test dashboard in browser** — launch `make dashboard` and verify all 4 pages render
- **Verify GIBS tiles load** — NASA GIBS tiles should load for conflict dates (Feb 28+)
- **S2 panels** — may need `make process` for sentinel2_rgb if panels aren't cached
- **Optional**: Run `make download-s2` if Isfahan data needs re-downloading (CDSE token issue from earlier)

## Known Issues
- `use_container_width` deprecation warning in Streamlit (cosmetic)
- GIBS tiles for future dates beyond NASA's processing lag may show blank
- Animation uses `st.rerun()` loop which causes visual flicker between frames
