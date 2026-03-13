"""Master analysis orchestrator.

Runs the full analysis pipeline: process -> analyze -> visualize.

Usage:
    python -m scripts.run_analysis
"""

import logging

logger = logging.getLogger(__name__)


def main():
    steps = [
        ("Process Wind", "src.process.wind_field", "process_wind"),
        ("Process TROPOMI Aerosol", "src.process.tropomi_grid", "grid_tropomi_aerosol"),
        ("Process Sentinel-2", "src.process.sentinel2_rgb", "process_all_sentinel2"),
        ("Aerosol Anomaly", "src.analyze.anomaly", "analyze_aerosol_anomaly"),
        ("Plume Trajectories", "src.analyze.plume_trajectory", "run_plume_trajectories"),
        ("Plume Plots", "viz.static.plume_tracks", "generate_all_plume_plots"),
        ("S2 Panels", "viz.static.sentinel2_panels", "generate_all_s2_panels"),
    ]

    for name, module_path, func_name in steps:
        logger.info("=== %s ===", name)
        try:
            module = __import__(module_path, fromlist=[func_name])
            func = getattr(module, func_name)
            func()
            logger.info("  Done: %s", name)
        except FileNotFoundError as e:
            logger.warning("  Skipped %s (missing data): %s", name, e)
        except Exception as e:
            logger.error("  Failed %s: %s", name, e)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    main()
