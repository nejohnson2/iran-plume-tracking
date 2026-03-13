"""Oil infrastructure sites and regions of interest across Iran.

Coordinates sourced from public knowledge of major Iranian oil/gas
infrastructure. Each site includes name, lat/lon, type, and notes.
"""

# Major oil infrastructure sites
# Format: {"name": str, "lat": float, "lon": float, "type": str, "notes": str}
OIL_INFRASTRUCTURE = [
    {
        "name": "Tehran Refinery (Shahr-e Rey)",
        "lat": 35.58,
        "lon": 51.43,
        "type": "refinery",
        "notes": "Major refinery south of Tehran, processing ~250k bbl/day",
    },
    {
        "name": "Tehran Oil Depot (Yaftabad)",
        "lat": 35.63,
        "lon": 51.31,
        "type": "storage",
        "notes": "Large fuel storage depot, western Tehran",
    },
    {
        "name": "Pardis Petrochemical Complex",
        "lat": 35.47,
        "lon": 52.04,
        "type": "petrochemical",
        "notes": "Major petrochemical complex east of Tehran",
    },
    {
        "name": "Abadan Refinery",
        "lat": 30.34,
        "lon": 48.28,
        "type": "refinery",
        "notes": "Historic refinery, one of the world's oldest",
    },
    {
        "name": "Isfahan Refinery",
        "lat": 32.60,
        "lon": 51.72,
        "type": "refinery",
        "notes": "Central Iran refinery, ~375k bbl/day capacity",
    },
    {
        "name": "Bandar Abbas Refinery",
        "lat": 27.19,
        "lon": 56.28,
        "type": "refinery",
        "notes": "Persian Gulf coast refinery",
    },
    {
        "name": "Tabriz Refinery",
        "lat": 37.97,
        "lon": 46.14,
        "type": "refinery",
        "notes": "Northwestern Iran refinery",
    },
    {
        "name": "Kharg Island Terminal",
        "lat": 29.24,
        "lon": 50.31,
        "type": "export_terminal",
        "notes": "Iran's largest oil export terminal, ~90% of crude exports",
    },
    {
        "name": "Lavan Island Terminal",
        "lat": 26.81,
        "lon": 53.36,
        "type": "export_terminal",
        "notes": "Secondary oil export terminal in Persian Gulf",
    },
    {
        "name": "Bushehr Petrochemical",
        "lat": 28.97,
        "lon": 50.84,
        "type": "petrochemical",
        "notes": "South Pars gas processing area",
    },
    {
        "name": "Mahshahr Petrochemical Zone",
        "lat": 30.56,
        "lon": 49.19,
        "type": "petrochemical",
        "notes": "Major petrochemical industrial zone, Khuzestan",
    },
    {
        "name": "Arak Refinery",
        "lat": 34.06,
        "lon": 49.72,
        "type": "refinery",
        "notes": "Central Iran refinery near Arak",
    },
    {
        "name": "Kermanshah Refinery",
        "lat": 34.35,
        "lon": 47.10,
        "type": "refinery",
        "notes": "Western Iran refinery",
    },
    {
        "name": "Shiraz Refinery",
        "lat": 29.57,
        "lon": 52.49,
        "type": "refinery",
        "notes": "Southern Iran refinery",
    },
    {
        "name": "Gachsaran Oil Field",
        "lat": 30.35,
        "lon": 50.80,
        "type": "oil_field",
        "notes": "Major onshore oil field, Khuzestan",
    },
    {
        "name": "Ahvaz Oil Field Complex",
        "lat": 31.32,
        "lon": 48.67,
        "type": "oil_field",
        "notes": "One of Iran's largest oil fields",
    },
    {
        "name": "Marun Oil Field",
        "lat": 31.10,
        "lon": 49.45,
        "type": "oil_field",
        "notes": "Major onshore oil field near Behbahan",
    },
]

# Infrastructure type colors for visualization
INFRASTRUCTURE_COLORS = {
    "refinery": "#FF4444",
    "storage": "#FF8800",
    "petrochemical": "#AA44FF",
    "export_terminal": "#4488FF",
    "oil_field": "#44AA44",
}

# Sentinel-2 tile targets for optical imagery analysis
# These are the highest-priority sites for before/after comparison
S2_TARGET_SITES = [
    "Tehran Refinery (Shahr-e Rey)",
    "Abadan Refinery",
    "Isfahan Refinery",
    "Kharg Island Terminal",
]
