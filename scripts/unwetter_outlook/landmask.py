"""Land/sea mask from the dashboard's own Natural Earth basemap (no download needed)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from matplotlib.path import Path as MplPath

ROOT = Path(__file__).resolve().parents[2]
BASEMAPS = [ROOT / "wettergefahren_basemap_50m.json", ROOT / "wettergefahren_basemap.json"]


def land_mask(lats: np.ndarray, lons: np.ndarray, basemap: Path | None = None) -> np.ndarray | None:
    path = basemap or next((p for p in BASEMAPS if p.is_file()), None)
    if path is None:
        return None
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    LON, LAT = np.meshgrid(lons, lats)
    pts = np.column_stack([LON.ravel(), LAT.ravel()])
    inside = np.zeros(len(pts), dtype=bool)
    lo0, lo1, la0, la1 = lons.min(), lons.max(), lats.min(), lats.max()
    for country in doc["countries"]:
        for poly in country["p"]:
            ring = np.asarray(poly[0], dtype=float)
            if ring[:, 0].max() < lo0 or ring[:, 0].min() > lo1 or ring[:, 1].max() < la0 or ring[:, 1].min() > la1:
                continue
            cand = ~inside & (pts[:, 0] >= ring[:, 0].min()) & (pts[:, 0] <= ring[:, 0].max()) & \
                (pts[:, 1] >= ring[:, 1].min()) & (pts[:, 1] <= ring[:, 1].max())
            if cand.any():
                idx = np.where(cand)[0]
                inside[idx[MplPath(ring).contains_points(pts[idx])]] = True
    return inside.reshape(LAT.shape)
