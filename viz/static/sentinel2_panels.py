"""Visualize Sentinel-2 before/after panels for oil infrastructure sites.

Usage:
    python -m viz.static.sentinel2_panels
"""

import logging
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import rasterio

from config.settings import CACHE_DIR, FIGURES_DIR

logger = logging.getLogger(__name__)

plt.rcParams.update({
    "figure.dpi": 150,
    "savefig.dpi": 200,
})


def plot_before_after(site_name: str, output_path: Path = None):
    """Create before/after panel for a site using RGB composites."""
    # Find RGB composites for this site
    rgb_files = sorted(CACHE_DIR.glob(f"s2_rgb_*{site_name.replace(' ', '_')}*.tif"))

    if len(rgb_files) < 2:
        # Try matching on partial name
        clean_name = site_name.split("(")[0].strip().replace(" ", "_")
        rgb_files = sorted(CACHE_DIR.glob(f"s2_rgb_*{clean_name}*.tif"))

    if len(rgb_files) < 2:
        logger.warning("Need at least 2 RGB composites for %s, found %d", site_name, len(rgb_files))
        return

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8))

    for ax, path, label in [
        (ax1, rgb_files[0], "Before"),
        (ax2, rgb_files[-1], "After"),
    ]:
        with rasterio.open(path) as src:
            rgb = src.read([1, 2, 3])
            rgb = np.clip(np.moveaxis(rgb, 0, -1), 0, 1)

        ax.imshow(rgb)
        ax.set_title(f"{label}\n{path.stem}", fontweight="bold")
        ax.axis("off")

    fig.suptitle(f"Sentinel-2 Before/After: {site_name}", fontsize=14, fontweight="bold")
    fig.tight_layout()

    output_path = output_path or FIGURES_DIR / f"s2_before_after_{site_name.replace(' ', '_')}.png"
    fig.savefig(output_path)
    plt.close(fig)
    logger.info("Saved before/after panel to %s", output_path)


def plot_burn_scar(output_path: Path = None):
    """Plot delta-NBR burn scar map."""
    dnbr_path = CACHE_DIR / "s2_delta_nbr.tif"
    if not dnbr_path.exists():
        logger.warning("No delta-NBR file found")
        return

    with rasterio.open(dnbr_path) as src:
        dnbr = src.read(1)

    fig, ax = plt.subplots(figsize=(10, 8))

    # NBR classification thresholds
    im = ax.imshow(
        dnbr, cmap="RdYlGn_r", vmin=-0.5, vmax=0.5,
    )
    plt.colorbar(im, ax=ax, label="Delta-NBR", shrink=0.8)
    ax.set_title("Burn Scar Detection (Delta-NBR)\nPositive = Burn Damage", fontweight="bold")
    ax.axis("off")

    output_path = output_path or FIGURES_DIR / "s2_burn_scar.png"
    fig.savefig(output_path)
    plt.close(fig)
    logger.info("Saved burn scar map to %s", output_path)


def generate_all_s2_panels():
    """Generate all Sentinel-2 visualizations."""
    from config.regions import S2_TARGET_SITES

    for site_name in S2_TARGET_SITES:
        plot_before_after(site_name)

    plot_burn_scar()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    generate_all_s2_panels()
