.PHONY: all dev download process analyze visualize dashboard clean

# Full pipeline
all: download process analyze visualize

# Dev mode: skip downloads, use cached data
dev: process analyze visualize

# --- Download (only wind needed; GIBS imagery is on-demand) ---
download: download-wind

download-wind:
	python -m src.acquire.wind

# --- Processing ---
process:
	python -m src.process.wind_field
	python -m src.process.tropomi_grid
	python -m src.process.sentinel2_rgb

# --- Analysis ---
analyze:
	python -m src.analyze.plume_trajectory
	python -m src.analyze.anomaly

# --- Static visualization ---
visualize:
	python -m viz.static.plume_tracks
	python -m viz.static.sentinel2_panels

# --- Interactive dashboard ---
dashboard:
	streamlit run viz/dashboard/app.py

# --- Cleanup (processed outputs, not raw data) ---
clean:
	rm -rf outputs/figures/* outputs/results/* outputs/cache/*
