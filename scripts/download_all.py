"""Master download orchestrator.

Downloads wind data for plume trajectory analysis.
GIBS satellite imagery is loaded on-demand (no download needed).

Usage:
    python -m scripts.download_all
    python -m scripts.download_all --source wind
"""

import argparse
import logging

logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description="Download satellite data")
    parser.add_argument(
        "--source",
        choices=["wind", "all"],
        default="all",
        help="Data source to download",
    )
    args = parser.parse_args()

    logger.info("=== Downloading wind data ===")
    try:
        from src.acquire.wind import download_wind_grid
        download_wind_grid()
    except Exception as e:
        logger.error("Failed to download wind data: %s", e)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    main()
