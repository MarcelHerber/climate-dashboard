"""Probability/score fields -> smooth, hand-drawn-looking GeoJSON polygons."""
from __future__ import annotations

import numpy as np
from contourpy import contour_generator, FillType
from matplotlib.path import Path
from scipy import ndimage

KM_PER_DEG = 111.2


# ---------------------------------------------------------------- ring helpers
def ring_area_km2(r: np.ndarray) -> float:
    lat0 = np.deg2rad(r[:, 1].mean())
    x = r[:, 0] * KM_PER_DEG * np.cos(lat0)
    y = r[:, 1] * KM_PER_DEG
    return 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def chaikin(r: np.ndarray, iterations: int = 2) -> np.ndarray:
    """Corner-cutting on a closed ring (first point != last point)."""
    for _ in range(iterations):
        nxt = np.roll(r, -1, axis=0)
        q = 0.75 * r + 0.25 * nxt
        s = 0.25 * r + 0.75 * nxt
        r = np.empty((2 * len(r), 2))
        r[0::2], r[1::2] = q, s
    return r


def rdp(points: np.ndarray, eps: float) -> np.ndarray:
    """Ramer–Douglas–Peucker for an open polyline (iterative)."""
    n = len(points)
    if n < 3:
        return points
    keep = np.zeros(n, dtype=bool)
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = points[i], points[j]
        seg = b - a
        L = np.hypot(*seg)
        pts = points[i + 1:j]
        if L == 0:
            d = np.hypot(*(pts - a).T)
        else:
            d = np.abs(seg[0] * (pts[:, 1] - a[1]) - seg[1] * (pts[:, 0] - a[0])) / L
        k = int(np.argmax(d))
        if d[k] > eps:
            m = i + 1 + k
            keep[m] = True
            stack += [(i, m), (m, j)]
    return points[keep]


def simplify_ring(r: np.ndarray, eps: float) -> np.ndarray:
    if len(r) < 8:
        return r
    # split at the point farthest from the first to keep the ring closed nicely
    far = int(np.argmax(np.hypot(*(r - r[0]).T)))
    a = rdp(np.vstack([r[:far + 1]]), eps)
    b = rdp(np.vstack([r[far:], r[:1]]), eps)
    return np.vstack([a[:-1], b[:-1]])


def orient(r: np.ndarray, ccw: bool) -> np.ndarray:
    s = np.sum((r[1:, 0] - r[:-1, 0]) * (r[1:, 1] + r[:-1, 1])) + \
        (r[0, 0] - r[-1, 0]) * (r[0, 1] + r[-1, 1])
    is_ccw = s < 0
    return r if is_ccw == ccw else r[::-1]


def close_round(r: np.ndarray, nd: int = 3) -> list:
    r = np.round(r, nd)
    out = r.tolist()
    out.append(out[0])
    return out


# ---------------------------------------------------------------- main API
class Contourer:
    def __init__(self, lons: np.ndarray, lats: np.ndarray, upsample: int = 3):
        self.up = max(int(upsample), 1)
        self.lons0, self.lats0 = lons, lats
        if self.up > 1:
            self.lons = np.linspace(lons[0], lons[-1], (lons.size - 1) * self.up + 1)
            self.lats = np.linspace(lats[0], lats[-1], (lats.size - 1) * self.up + 1)
        else:
            self.lons, self.lats = lons, lats
        dx = float(abs(self.lons[1] - self.lons[0]))
        self.eps = 0.35 * dx            # simplification tolerance (deg)
        self._grid_pts = None

    def _zoom(self, z: np.ndarray) -> np.ndarray:
        if self.up == 1:
            return z
        # bilinear (no overshoot -> no artificial holes on plateaus), then a light blur
        zz = ndimage.zoom(z.astype(np.float32), self.up, order=1, mode="nearest", grid_mode=False)
        zz = ndimage.gaussian_filter(zz, sigma=0.6 * self.up, mode="nearest")
        return zz[: self.lats.size, : self.lons.size]

    def polygons(self, z: np.ndarray, threshold: float, min_area_km2: float,
                 min_hole_km2: float = 4000.0) -> list:
        """Area where z >= threshold as a list of GeoJSON polygon coordinate arrays."""
        zz = self._zoom(z)
        if np.nanmax(zz) < threshold:
            return []
        # pad so that areas touching the domain edge are closed cleanly
        zp = np.pad(zz, 1, mode="constant", constant_values=-1e9)
        dlon = self.lons[1] - self.lons[0]
        dlat = self.lats[1] - self.lats[0]
        lp = np.concatenate([[self.lons[0] - dlon], self.lons, [self.lons[-1] + dlon]])
        tp = np.concatenate([[self.lats[0] - dlat], self.lats, [self.lats[-1] + dlat]])
        gen = contour_generator(x=lp, y=tp, z=zp, fill_type=FillType.OuterOffset)
        pts_list, offs_list = gen.filled(threshold, 1e12)
        polys = []
        for pts, offs in zip(pts_list, offs_list):
            rings = [pts[offs[i]:offs[i + 1]] for i in range(len(offs) - 1)]
            outer = rings[0][:-1] if np.allclose(rings[0][0], rings[0][-1]) else rings[0]
            if len(outer) < 4 or ring_area_km2(outer) < min_area_km2:
                continue
            outer = self._clip(simplify_ring(chaikin(outer), self.eps))
            if len(outer) < 4:
                continue
            coords = [close_round(orient(outer, ccw=True))]
            for h in rings[1:]:
                h = h[:-1] if np.allclose(h[0], h[-1]) else h
                if len(h) < 4 or ring_area_km2(h) < min_hole_km2:
                    continue
                h = self._clip(simplify_ring(chaikin(h), self.eps))
                if len(h) >= 4:
                    coords.append(close_round(orient(h, ccw=False)))
            polys.append(coords)
        return polys

    def _clip(self, r: np.ndarray) -> np.ndarray:
        r[:, 0] = np.clip(r[:, 0], self.lons[0], self.lons[-1])
        r[:, 1] = np.clip(r[:, 1], self.lats[0], self.lats[-1])
        return r

    # --------------------------------------------------- sampling inside polygons
    def mask_for(self, coords: list) -> np.ndarray:
        """Boolean mask on the ORIGINAL grid for points inside a polygon (with holes)."""
        if self._grid_pts is None:
            LON, LAT = np.meshgrid(self.lons0, self.lats0)
            self._grid_pts = np.column_stack([LON.ravel(), LAT.ravel()])
        inside = Path(np.asarray(coords[0])).contains_points(self._grid_pts)
        for h in coords[1:]:
            inside &= ~Path(np.asarray(h)).contains_points(self._grid_pts)
        return inside.reshape(self.lats0.size, self.lons0.size)
