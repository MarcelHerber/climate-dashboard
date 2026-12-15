"""Turn per-member daily fields into neighbourhood probabilities and levels."""
from __future__ import annotations

import numpy as np
from scipy import ndimage

from config import HAZARDS, NEIGHBORHOOD_KM
from fields import DayAccumulator, Grid

KM_PER_DEG = 111.2


def _ellipse(ry: float, rx: float) -> np.ndarray:
    ny, nx = int(np.ceil(ry)), int(np.ceil(rx))
    y, x = np.mgrid[-ny:ny + 1, -nx:nx + 1]
    fp = (y / max(ry, 1e-6)) ** 2 + (x / max(rx, 1e-6)) ** 2 <= 1.0
    fp[ny, nx] = True
    return fp


def neighborhood_any(stack: np.ndarray, grid: Grid, radius_km: float = NEIGHBORHOOD_KM) -> np.ndarray:
    """stack: bool (members, ny, nx). Returns bool: event within radius of each point."""
    out = np.zeros_like(stack, dtype=bool)
    ry = radius_km / (KM_PER_DEG * grid.dlat)
    # process latitude bands, each with its own (wider towards the pole) footprint
    band_edges = np.arange(grid.lats.min(), grid.lats.max() + 2.5, 2.5)
    for lo, hi in zip(band_edges[:-1], band_edges[1:]):
        rows = np.where((grid.lats >= lo) & (grid.lats < hi + 1e-9))[0]
        if rows.size == 0:
            continue
        latc = np.deg2rad(0.5 * (lo + hi))
        rx = radius_km / (KM_PER_DEG * np.cos(latc) * grid.dlon)
        fp = _ellipse(ry, rx)
        r0 = max(rows[0] - fp.shape[0], 0)
        r1 = min(rows[-1] + fp.shape[0] + 1, stack.shape[1])
        sub = ndimage.binary_dilation(stack[:, r0:r1, :], structure=fp[None, :, :])
        out[:, rows, :] = sub[:, rows - r0, :]
    return out


def probability(stack: np.ndarray, grid: Grid, sigma_km: float) -> np.ndarray:
    p = neighborhood_any(stack, grid).mean(axis=0).astype(np.float32)
    if sigma_km > 0:
        sy = sigma_km / (KM_PER_DEG * grid.dlat)
        sx = sigma_km / (KM_PER_DEG * np.cos(np.deg2rad(grid.lats.mean())) * grid.dlon)
        p = ndimage.gaussian_filter(p, sigma=(sy, sx), mode="nearest")
    return np.clip(p, 0, 1)


def level_score(p_sev: np.ndarray, p_ext: np.ndarray, rules: dict) -> np.ndarray:
    """Continuous score that crosses 1, 2, 3 exactly at the level thresholds,
    so contours of the score are smooth level boundaries."""
    l1, l2, l3 = rules["l1"], rules["l2"], rules["l3"]
    s12 = np.interp(p_sev, [0.0, l1, l2], [0.0, 1.0, 2.0]).astype(np.float32)
    s3 = 2.0 + np.clip(p_ext / l3, 0.0, 1.0)
    return np.where(s12 >= 2.0, np.maximum(s12, s3), s12).astype(np.float32)


def heat_thresholds(grid: Grid):
    h = HAZARDS["heat"]
    lat2d = np.repeat(grid.lats[:, None], grid.lons.size, axis=1)
    sev = h["severe_at37"] + h["severe_slope"] * (lat2d - 37.0)
    return sev, sev + h["extreme_offset"]


def coastal_mask(grid: Grid, buffer_km: float = 30.0) -> np.ndarray:
    if grid.land is None:
        return np.ones(grid.shape, dtype=bool)
    return neighborhood_any(grid.land[None], grid, buffer_km)[0]


def compute_day(acc: DayAccumulator, grid: Grid, sigma_km: float) -> dict:
    """Returns {hazard_id: {"p_sev","p_ext","score"}} plus "thunder": p."""
    a = acc.arrays
    exceed = {}
    if "wind_max" in a:
        exceed["wind"] = (a["wind_max"] >= HAZARDS["wind"]["severe"], a["wind_max"] >= HAZARDS["wind"]["extreme"])
    if "rain" in a:
        exceed["rain"] = (a["rain"] >= HAZARDS["rain"]["severe"], a["rain"] >= HAZARDS["rain"]["extreme"])
    if "snow" in a:
        exceed["snow"] = (a["snow"] >= HAZARDS["snow"]["severe"], a["snow"] >= HAZARDS["snow"]["extreme"])
    if "ice" in a:
        exceed["ice"] = (a["ice"] >= HAZARDS["ice"]["severe"], a["ice"] >= HAZARDS["ice"]["extreme"])
    if "tmax" in a:
        ts, te = heat_thresholds(grid)
        exceed["heat"] = (a["tmax"] >= ts[None], a["tmax"] >= te[None])
    if "conv_sev" in a:
        exceed["convective"] = (a["conv_sev"], a["conv_ext"])

    coast = coastal_mask(grid)
    out = {}
    for hid, (sev, ext) in exceed.items():
        p_sev = probability(sev, grid, sigma_km)
        p_ext = probability(ext, grid, sigma_km)
        if HAZARDS[hid]["land_only"]:
            p_sev = np.where(coast, p_sev, 0.0)
            p_ext = np.where(coast, p_ext, 0.0)
        out[hid] = {"p_sev": p_sev, "p_ext": p_ext,
                    "score": level_score(p_sev, p_ext, HAZARDS[hid]["levels"])}
    if "thunder" in a:
        out["thunder"] = {"p": probability(a["thunder"], grid, sigma_km)}
    return out
