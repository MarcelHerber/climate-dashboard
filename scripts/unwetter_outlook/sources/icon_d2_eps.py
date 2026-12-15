"""DWD ICON-D2-EPS (20 members, 2.2 km, native triangular grid) for the Central-Europe outlook.

Uses the DWD open-data v1 layout (since December 2026):
    /weather/nwp/v1/m/icon-d2-eps/p/<PARAM>/r/<YYYY-MM-DDTHH:MM>/e/<NN>/s/PT<HHH>H<MM>M.grib2
Cell coordinates come from CLAT/CLON (+0 h) of the same cycle (EPS tree first, then ICON-D2,
which runs on the same grid). Fields are aggregated onto a regular grid by taking the maximum
of all native cells inside each target cell (hazard-conservative), gaps filled by nearest cell.

Everything is discovered from the directory listings – parameters that DWD does not publish
for the ensemble are simply skipped, so the region degrades gracefully.
"""
from __future__ import annotations

import logging
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from fields import Grid, StepFields

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # scripts/ for dwd_icon_v1
import dwd_icon_v1 as dwd  # noqa: E402

LOG = logging.getLogger("outlook.icon_d2_eps")
MODEL = "icon-d2-eps"
MEMBER_RE = re.compile(r'href="(\d{2,3})/"')
PARAM_RE = re.compile(r'href="([A-Z0-9_]+)/"')

# hourly fields we use if published (first match wins for each role)
ROLES = {
    "gust": ["VMAX_10M"],
    "precip_acc": ["TOT_PREC"],
    "cape": ["CAPE_ML", "CAPE_CON"],
    "lightning": ["LPI_MAX", "LPI_CON_MAX", "LPI"],
    "hail": ["DHAIL_MX"],
    "tmax": ["TMAX_2M", "T_2M"],
}
SNOW_ACC = ["SNOW_GSP", "SNOW_CON"]          # accumulated, summed at window boundaries
LIGHTNING_MIN = 1.0                           # LPI threshold (J/kg) for "lightning likely"


def member_url(param: str, cycle: datetime, member: int, hour: int) -> str:
    return f"{dwd.ROOT}/{MODEL}/p/{param}/r/{dwd.run_label(cycle)}/e/{member:02d}/s/PT{hour:03d}H00M.grib2"


class Regridder:
    def __init__(self, lat: np.ndarray, lon: np.ndarray, bbox, step: float):
        lo0, la0, lo1, la1 = bbox
        self.lats = np.round(np.arange(la0, la1 + step / 2, step), 4)
        self.lons = np.round(np.arange(lo0, lo1 + step / 2, step), 4)
        ny, nx = self.lats.size, self.lons.size
        iy = np.floor((lat - la0) / step + 0.5).astype(int)
        ix = np.floor((lon - lo0) / step + 0.5).astype(int)
        ok = (iy >= 0) & (iy < ny) & (ix >= 0) & (ix < nx)
        self.src = np.where(ok)[0]
        tgt = iy[ok] * nx + ix[ok]
        order = np.argsort(tgt, kind="stable")
        self.src, tgt = self.src[order], tgt[order]
        self.cells, self.starts = np.unique(tgt, return_index=True)
        # nearest native cell for target cells without any native cell inside
        LON, LAT = np.meshgrid(self.lons, self.lats)
        empty = np.setdiff1d(np.arange(ny * nx), self.cells)
        xyz = lambda la, lo: np.column_stack([np.cos(np.radians(la)) * np.cos(np.radians(lo)),  # noqa: E731
                                              np.cos(np.radians(la)) * np.sin(np.radians(lo)),
                                              np.sin(np.radians(la))])
        tree = cKDTree(xyz(lat, lon))
        d, nn = tree.query(xyz(LAT.ravel()[empty], LON.ravel()[empty]))
        keep = d * 6371.0 < 3.0 * step * 111.0
        self.empty, self.empty_nn = empty[keep], nn[keep]
        self.shape = (ny, nx)

    def __call__(self, v: np.ndarray) -> np.ndarray:
        out = np.full(self.shape[0] * self.shape[1], np.nan, dtype=np.float32)
        vals = np.where(np.isfinite(v), v, -np.inf)[self.src]
        agg = np.maximum.reduceat(vals, self.starts)
        agg[~np.isfinite(agg)] = np.nan
        out[self.cells] = agg
        out[self.empty] = v[self.empty_nn]
        return out.reshape(self.shape)


class IconD2EpsSource:
    name = "icon_d2_eps"

    def __init__(self, region: dict, workers: int = 16):
        self.region = region
        self.workers = workers
        self.regrid = None
        self.members: list[int] = []
        self.params: dict[str, str] = {}
        self.snow_params: list[str] = []

    # ------------------------------------------------------------ discovery
    def discover(self, now: datetime, n_days: int, min_cover_h: float = 18.0):
        from fields import day_windows
        listing = dwd.http_get(f"{dwd.ROOT}/{MODEL}/p/", retries=2, timeout=30)
        if listing is None:
            raise RuntimeError("ICON-D2-EPS: Parameterliste nicht erreichbar")
        available = set(PARAM_RE.findall(listing.decode("utf-8", "replace")))
        self.params = {role: next((p for p in cands if p in available), None) for role, cands in ROLES.items()}
        self.params = {k: v for k, v in self.params.items() if v}
        self.snow_params = [p for p in SNOW_ACC if p in available]
        LOG.info("ICON-D2-EPS Parameter: %s, Schnee: %s", self.params, self.snow_params)
        if "gust" not in self.params or "precip_acc" not in self.params:
            raise RuntimeError("ICON-D2-EPS: VMAX_10M/TOT_PREC fehlen")

        for cycle in dwd.main_cycles(now, every=3, back=10, include_current=True):
            members = self._members(self.params["gust"], cycle)
            if len(members) < 10:
                continue
            steps = self._steps(self.params["gust"], cycle, members[0])
            if not steps:
                continue
            max_h = max(steps)
            windows = day_windows(cycle, n_days, 6, min_lead_h=2.0)
            cover = (min(windows[0].end, cycle + timedelta(hours=max_h)) - windows[0].start).total_seconds() / 3600
            if cover >= min_cover_h:
                self.members = members
                kept = []
                for w in windows:
                    end = min(w.end, cycle + timedelta(hours=max_h))
                    hours = (end - w.start).total_seconds() / 3600
                    if hours >= 12:
                        w.end = end
                        w.hours_covered = hours
                        kept.append(w)
                LOG.info("ICON-D2-EPS Lauf %s: %d Member, bis +%d h, %d Tag(e)", dwd.run_label(cycle),
                         len(members), max_h, len(kept))
                return cycle, kept
        raise RuntimeError("ICON-D2-EPS: kein ausreichend langer, vollständiger Lauf gefunden")

    def _members(self, param, cycle):
        raw = dwd.http_get(f"{dwd.ROOT}/{MODEL}/p/{param}/r/{dwd.run_label(cycle)}/e/", retries=2, timeout=30)
        return sorted({int(m) for m in MEMBER_RE.findall(raw.decode("utf-8", "replace"))}) if raw else []

    def _steps(self, param, cycle, member):
        raw = dwd.http_get(f"{dwd.ROOT}/{MODEL}/p/{param}/r/{dwd.run_label(cycle)}/e/{member:02d}/s/",
                           retries=2, timeout=30)
        if raw is None:
            return []
        return sorted({int(h) for h, m in dwd.STEP_RE.findall(raw.decode("utf-8", "replace")) if m == "00"})

    def _coordinates(self, cycle):
        errors = []
        for model in (MODEL, "icon-d2"):
            for c in [cycle] + [cycle - timedelta(hours=3 * i) for i in range(1, 5)]:
                try:
                    return dwd.coordinates(model, c)
                except Exception as exc:
                    errors.append(f"{model} {dwd.run_label(c)}: {exc}")
        raise RuntimeError("ICON-D2 Koordinaten nicht verfügbar: " + "; ".join(errors[-3:]))

    # ------------------------------------------------------------ download
    def _field(self, param, cycle, member, hour):
        """Download one member field and aggregate it onto the regular grid right away."""
        raw = dwd.http_get(member_url(param, cycle, member, hour), retries=3, timeout=90)
        if not dwd.is_complete_grib(raw):
            return None
        with dwd.open_message(raw) as h:
            return self.regrid(dwd.values(h, np.float32))

    def _load_hour(self, pool, cycle, hour, boundary):
        tasks = [(role, param) for role, param in self.params.items()]
        if boundary:
            tasks += [("snow_acc", p) for p in self.snow_params]
        jobs = {(role, param, m): pool.submit(self._field, param, cycle, m, hour)
                for role, param in tasks for m in self.members}
        out: dict = {}
        for (role, param, m), fut in jobs.items():
            arr = fut.result()
            stack = out.setdefault(role, np.full((len(self.members),) + self.regrid.shape, np.nan, np.float32))
            if arr is None:
                continue
            i = self.members.index(m)
            if role == "snow_acc":
                stack[i] = np.where(np.isnan(stack[i]), arr, stack[i] + arr)
            else:
                stack[i] = arr
        for role, stack in out.items():
            if not np.isfinite(stack).any():
                out[role] = None
        return out

    def grid(self) -> Grid:
        return Grid(self.regrid.lats, self.regrid.lons)

    def stream(self, run: datetime, windows):
        lat, lon = self._coordinates(run)
        self.regrid = Regridder(lat, lon, self.region["bbox"], self.region["grid_step"])
        base = int((windows[0].start - run).total_seconds() // 3600)
        end = int((windows[-1].end - run).total_seconds() // 3600)
        hours = list(range(max(base, 0), end + 1))
        bounds = {int((w.start - run).total_seconds() // 3600) for w in windows} | \
                 {int((w.end - run).total_seconds() // 3600) for w in windows}
        LOG.info("ICON-D2-EPS: lade +%d…+%d h für %d Member", hours[0], hours[-1], len(self.members))
        prev_acc, prev_snow = None, None
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            for hour in hours:
                f = self._load_hour(pool, run, hour, hour in bounds)
                acc = f.get("precip_acc")
                if acc is None:
                    raise RuntimeError(f"ICON-D2-EPS: TOT_PREC +{hour} h fehlt")
                snow = None
                if f.get("snow_acc") is not None:
                    if prev_snow is not None:
                        snow = np.clip(f["snow_acc"] - prev_snow, 0, None)   # mm w.e. ≈ cm
                    prev_snow = f["snow_acc"]
                if prev_acc is not None:
                    lpi = f.get("lightning")
                    yield StepFields(
                        valid_end=run + timedelta(hours=hour), hours=1.0,
                        gust=f.get("gust"), precip=np.clip(acc - prev_acc, 0, None), snow=snow,
                        tmax=(f["tmax"] - 273.15) if f.get("tmax") is not None else None,
                        cape=f.get("cape"),
                        lightning=(lpi >= LIGHTNING_MIN) if lpi is not None else None,
                        hail=f.get("hail"),
                    )
                prev_acc = acc
