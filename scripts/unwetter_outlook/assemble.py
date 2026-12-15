"""Assemble GeoJSON + German summary text for one region/run."""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np

from config import HAZARDS, MIN_AREA_KM2, PROB_LEVELS, THUNDER_LINES
from geometry import Contourer, ring_area_km2
from places import describe, join_names

WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def fmt_time(t: datetime) -> str:
    return f"{WEEKDAYS[t.weekday()]} {t:%d.%m.} {t:%H} UTC"


def iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def pct(x: float) -> int:
    return int(round(100 * float(x)))


def label_point(mask: np.ndarray, grid) -> list | None:
    """Point deepest inside a mask (largest distance to its edge) – where a label fits best."""
    if not mask.any():
        return None
    from scipy import ndimage
    dist = ndimage.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1]
    iy, ix = np.unravel_index(int(np.argmax(dist)), dist.shape)
    return [round(float(grid.lons[ix]), 3), round(float(grid.lats[iy]), 3)]


def _feature(coords, props):
    return {"type": "Feature", "properties": props,
            "geometry": {"type": "Polygon", "coordinates": coords}}


def build_day(day, result: dict, grid, contourer: Contourer) -> dict:
    hazard_ids = [h for h in HAZARDS if h in result]
    overview, per_hazard, text = [], {}, []

    # ---------------- per-hazard layers
    LATg, LONg = np.meshgrid(grid.lats, grid.lons, indexing="ij")
    for hid in hazard_ids:
        r = result[hid]
        feats = []
        for p in PROB_LEVELS:
            for c in contourer.polygons(r["p_sev"], p, MIN_AREA_KM2["prob"], MIN_AREA_KM2["hole"]):
                feats.append(_feature(c, {"kind": "prob", "prob": p}))
        for k in (1, 2, 3):
            for c in contourer.polygons(r["score"], k - 1e-3, MIN_AREA_KM2["level"], MIN_AREA_KM2["hole"]):
                m = contourer.mask_for(c)
                ring = m & (r["score"] < k + 1 - 1e-3) if k < 3 else m
                if ring.sum() < 3:
                    ring = m
                feats.append(_feature(c, {"kind": "level", "level": k,
                                          "p_sev": pct(r["p_sev"][ring].max()) if ring.any() else None,
                                          "p_ext": pct(r["p_ext"][ring].max()) if ring.any() else None,
                                          "areas": describe(LATg[ring], LONg[ring]) if ring.any() else [],
                                          "label": label_point(ring, grid)}))
        per_hazard[hid] = {"type": "FeatureCollection", "features": feats}

    # ---------------- combined overview levels
    max_level = 0
    LAT, LON = np.meshgrid(grid.lats, grid.lons, indexing="ij")
    if hazard_ids:
        combined = np.max(np.stack([result[h]["score"] for h in hazard_ids]), axis=0)
        for k in (1, 2, 3):
            for c in contourer.polygons(combined, k - 1e-3, MIN_AREA_KM2["level"], MIN_AREA_KM2["hole"]):
                m = contourer.mask_for(c)
                if not m.any():
                    continue
                # describe the part of this area that is NOT covered by the next higher level
                ring = m & (combined < k + 1 - 1e-3) if k < 3 else m
                if ring.sum() < 3:
                    ring = m
                hz, probs = [], {}
                for hid in hazard_ids:
                    s = result[hid]["score"][ring]
                    if (s >= k - 1e-3).sum() >= max(1, 0.03 * ring.sum()):
                        hz.append(hid)
                    ps, pe = result[hid]["p_sev"][ring].max(), result[hid]["p_ext"][ring].max()
                    if ps >= 0.05:
                        probs[hid] = {"sev": pct(ps), "ext": pct(pe)}
                hz.sort(key=lambda h: -result[h]["score"][ring].max())
                land = grid.land[ring] if grid.land is not None else None
                areas = describe(LAT[ring], LON[ring], land)
                overview.append(_feature(c, {"kind": "level", "level": k, "hazards": hz,
                                             "probs": probs, "areas": areas,
                                             "label": label_point(ring, grid),
                                             "area_km2": int(ring_area_km2(np.asarray(c[0])))}))
                max_level = max(max_level, k)

    # ---------------- thunder lines
    if "thunder" in result:
        pth = result["thunder"]["p"]
        for i, p in enumerate(THUNDER_LINES):
            upper = THUNDER_LINES[i + 1] if i + 1 < len(THUNDER_LINES) else 2.0
            for c in contourer.polygons(pth, p, MIN_AREA_KM2["thunder"], MIN_AREA_KM2["hole"]):
                m = contourer.mask_for(c)
                ring = m & (pth < upper)
                if ring.sum() < 3:
                    ring = m
                overview.append(_feature(c, {"kind": "thunder", "prob": p,
                                             "areas": describe(LAT[ring], LON[ring]) if ring.any() else []}))

    # ---------------- text
    lv = [f for f in overview if f["properties"]["kind"] == "level"]
    lv.sort(key=lambda f: (-f["properties"]["level"], -f["properties"]["area_km2"]))
    for f in lv:
        p = f["properties"]
        if not p["areas"] or not p["hazards"]:
            continue
        parts = []
        for hid in p["hazards"]:
            h, pr = HAZARDS[hid], p["probs"].get(hid, {"sev": 0, "ext": 0})
            s = f"{h['severe_short']} {pr['sev']} %"
            if pr["ext"] >= 5:
                s += f", {h['extreme_short']} {pr['ext']} %"
            parts.append(s)
        text.append({"level": p["level"], "hazards": p["hazards"], "areas": join_names(p["areas"]),
                     "probs": {h: p["probs"].get(h, {"sev": 0, "ext": 0}) for h in p["hazards"]},
                     "detail": "; ".join(parts)})
        if len(text) >= 8:
            break
    thunder_text = []
    for f in sorted([f for f in overview if f["properties"]["kind"] == "thunder"],
                    key=lambda f: (-f["properties"]["prob"], -ring_area_km2(np.asarray(f["geometry"]["coordinates"][0])))):
        p = f["properties"]
        if p["areas"] and len(thunder_text) < 4:
            thunder_text.append({"prob": pct(p["prob"]), "areas": join_names(p["areas"][:3])})

    if max_level == 0:
        headline = "Keine organisierten Unwetter erwartet (Level 0)."
    else:
        top = [f["properties"] for f in lv if f["properties"]["level"] == max_level]
        hz = sorted({h for t in top for h in t["hazards"][:2]}, key=list(HAZARDS).index)
        headline = f"Höchste Stufe: Level {max_level} – " + ", ".join(HAZARDS[h]["short"] for h in hz)

    return {
        "index": day.index,
        "start": iso(day.start), "end": iso(day.end),
        "label": f"{fmt_time(day.start)} – {fmt_time(day.end)}",
        "hours_covered": day_hours(day),
        "max_level": max_level,
        "headline": headline,
        "text": text,
        "thunder_text": thunder_text,
        "overview": {"type": "FeatureCollection", "features": overview},
        "hazards": per_hazard,
    }


def day_hours(day):
    return getattr(day, "hours_covered", None)
