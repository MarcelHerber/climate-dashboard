"""Central configuration: domains, hazards, thresholds and level rules.

Everything a forecaster would want to tune lives here.

Level logic (ESTOFEX-style, per hazard):
    Level 1: P(severe)  >= l1   within 40 km of a point
    Level 2: P(severe)  >= l2
    Level 3: P(extreme) >= l3   (and Level-2 criterion met)
Probabilities are the fraction of ensemble members that exceed the
threshold somewhere within NEIGHBORHOOD_KM of the point.
"""

NEIGHBORHOOD_KM = 40.0

# Outlook days run from 06 UTC to 06 UTC (like ESTOFEX).
DAY_START_HOUR_UTC = 6

# Probability contours drawn in the per-hazard view (fraction 0..1).
PROB_LEVELS = [0.05, 0.15, 0.30, 0.50, 0.70]

# Lightning ("Gewitter") lines on the overview map.
THUNDER_LINES = [0.15, 0.50]

# Minimum polygon areas (km^2) – removes speckles so the map looks hand-drawn.
MIN_AREA_KM2 = {"level": 6000.0, "prob": 4000.0, "thunder": 8000.0, "hole": 4000.0}

REGIONS = {
    "europe": {
        "label": "Europa",
        "source": "ecmwf_ens",
        "model_label": "ECMWF IFS ENS (51 Member, 0,25°)",
        "bbox": [-25.0, 32.0, 45.0, 72.0],     # lon_min, lat_min, lon_max, lat_max
        "days": 3,
        "smooth_sigma_km": 22.0,
        "upsample": 3,
    },
    "central": {
        "label": "Mitteleuropa",
        "source": "icon_d2_eps",
        "model_label": "DWD ICON-D2-EPS (20 Member, 2,2 km)",
        "bbox": [-3.5, 43.5, 20.0, 57.5],
        "grid_step": 0.05,                       # target regular grid (deg)
        "days": 2,
        "smooth_sigma_km": 12.0,
        "upsample": 2,
        "experimental": True,
    },
}

# Colour + text metadata are mirrored in the web page; keep ids stable.
HAZARDS = {
    "convective": {
        "severe_short": "schwere Gewitter", "extreme_short": "extreme Gewitter (großer Hagel, Tornados)",
        "label": "Gewitter-Unwetter",
        "short": "Gewitter",
        "icon": "⚡",
        "severe_text": "schwere Gewitter (Hagel ≥ 2 cm, Böen ≥ 90 km/h, Sturzfluten)",
        "extreme_text": "extrem schwere Gewitter (Hagel ≥ 5 cm, Böen ≥ 115 km/h, Tornados)",
        "levels": {"l1": 0.10, "l2": 0.30, "l3": 0.30},
        "land_only": False,
    },
    "wind": {
        "severe_short": "Sturmböen ≥ 90 km/h", "extreme_short": "Orkanböen ≥ 118 km/h",
        "label": "Sturm",
        "short": "Sturm",
        "icon": "🌬",
        "severe": 25.0,        # m/s  (90 km/h)
        "extreme": 32.7,       # m/s  (118 km/h, Orkan)
        "severe_text": "Sturmböen ≥ 90 km/h",
        "extreme_text": "Orkanböen ≥ 118 km/h",
        "levels": {"l1": 0.15, "l2": 0.40, "l3": 0.30},
        "land_only": True,
    },
    "rain": {
        "severe_short": "Regen ≥ 50 mm/24 h", "extreme_short": "Regen ≥ 100 mm/24 h",
        "label": "Starkregen / Dauerregen",
        "short": "Starkregen",
        "icon": "🌧",
        "severe": 50.0,        # mm / 24 h
        "extreme": 100.0,
        "severe_text": "≥ 50 mm Regen in 24 h",
        "extreme_text": "≥ 100 mm Regen in 24 h",
        "levels": {"l1": 0.15, "l2": 0.40, "l3": 0.30},
        "land_only": True,
    },
    "snow": {
        "severe_short": "Neuschnee ≥ 20 cm", "extreme_short": "Neuschnee ≥ 40 cm",
        "label": "Schneefall",
        "short": "Schnee",
        "icon": "❄",
        "severe": 20.0,        # cm / 24 h (10:1 ratio from water equivalent)
        "extreme": 40.0,
        "severe_text": "≥ 20 cm Neuschnee in 24 h",
        "extreme_text": "≥ 40 cm Neuschnee in 24 h",
        "levels": {"l1": 0.15, "l2": 0.40, "l3": 0.30},
        "land_only": True,
    },
    "ice": {
        "severe_short": "Glatteis durch gefrierenden Regen", "extreme_short": "starker Eisregen ≥ 5 mm",
        "label": "Glatteis / gefrierender Regen",
        "short": "Glatteis",
        "icon": "🧊",
        "severe": 1.0,         # mm freezing precipitation / 24 h
        "extreme": 5.0,
        "severe_text": "gefrierender Regen ≥ 1 mm (Glatteis)",
        "extreme_text": "gefrierender Regen ≥ 5 mm (Eisregen, Eisbruch)",
        "levels": {"l1": 0.10, "l2": 0.30, "l3": 0.30},
        "land_only": True,
    },
    "heat": {
        "severe_short": "starke Hitze", "extreme_short": "extreme Hitze",
        "label": "Hitze",
        "short": "Hitze",
        "icon": "🌡",
        # latitude-dependent thresholds (°C): severe = a + b*(lat-37)
        "severe_at37": 40.0, "severe_slope": -0.57,
        "extreme_offset": 4.0,
        "severe_text": "starke Hitze (regional angepasste Schwelle)",
        "extreme_text": "extreme Hitze (regional angepasste Schwelle)",
        "levels": {"l1": 0.20, "l2": 0.50, "l3": 0.40},
        "land_only": True,
    },
}

# Convective proxies (per member, per time step).
THUNDER = {"cape_min": 100.0, "precip3h_min": 0.3}         # J/kg, mm per 3 h
CONVECTIVE = {
    # WMAXSHEAR = sqrt(2*CAPE) * deep-layer shear  (m^2/s^2), cf. Taszarek et al. 2020
    "wmaxshear_severe": 500.0,
    "wmaxshear_extreme": 1000.0,
    "cape_extreme_min": 800.0,
    "gust_severe": 25.0,           # convective gust with thunder
    "precip3h_severe": 25.0,       # flash-flood proxy on a 28 km grid
}

# freezing precipitation types in ECMWF ptype
PTYPE_FREEZING = (3, 12)
