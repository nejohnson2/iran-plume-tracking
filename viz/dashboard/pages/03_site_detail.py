"""Site Detail dashboard page.

Sentinel-2 before/after comparisons of oil infrastructure sites
showing smoke and burn damage at high resolution.
"""

import numpy as np
import rasterio
import streamlit as st

from config.settings import CACHE_DIR, FIGURES_DIR
from config.regions import S2_TARGET_SITES

st.header("Site Detail")
st.markdown("High-resolution Sentinel-2 imagery showing smoke and burn damage at individual sites.")

# Check for available imagery
rgb_files = sorted(CACHE_DIR.glob("s2_rgb_*.tif"))
static_figures = sorted(FIGURES_DIR.glob("s2_before_after_*.png"))

if not rgb_files and not static_figures:
    st.warning("No Sentinel-2 imagery available. Run the Sentinel-2 pipeline first.")
    st.code("make download-s2\nmake process", language="bash")
    st.info(
        "Sentinel-2 download requires a free Copernicus Data Space account. "
        "Register at https://dataspace.copernicus.eu/ and add credentials to .env"
    )
    st.stop()

# Before/after comparison panels
if static_figures:
    st.subheader("Before/After Comparisons")
    for fig_path in static_figures:
        site_name = fig_path.stem.replace("s2_before_after_", "").replace("_", " ")
        st.markdown(f"### {site_name}")
        st.image(str(fig_path), use_container_width=True)

# Interactive GeoTIFF viewer
if rgb_files:
    st.subheader("Individual Scenes")

    selected_file = st.selectbox(
        "Select scene",
        rgb_files,
        format_func=lambda x: x.stem.replace("s2_rgb_", ""),
    )

    if selected_file:
        with rasterio.open(selected_file) as src:
            rgb = src.read([1, 2, 3])
            rgb = np.clip(np.moveaxis(rgb, 0, -1), 0, 1)

        st.image(rgb, caption=selected_file.stem, use_container_width=True)

# Burn scar detection
dnbr_path = CACHE_DIR / "s2_delta_nbr.tif"
burn_fig = FIGURES_DIR / "s2_burn_scar.png"

if burn_fig.exists():
    st.subheader("Burn Scar Detection (Delta-NBR)")
    st.image(str(burn_fig), use_container_width=True)
    st.markdown("""
    **Interpretation:**
    - Positive values (red) indicate burn damage
    - Values > 0.27: moderate-high severity burn
    - Values > 0.66: high severity burn
    """)
elif dnbr_path.exists():
    st.subheader("Burn Scar Detection (Delta-NBR)")
    with rasterio.open(dnbr_path) as src:
        dnbr = src.read(1)
    st.image(
        np.clip((dnbr + 0.5) / 1.0, 0, 1),
        caption="Delta-NBR (brighter = more burn damage)",
        use_container_width=True,
    )
