"""ECMWF IFS ENS (open data, 0.25°, control + 50 members) for the Europe outlook.

Per 3-hourly step we load:
  sfc: 10fg (max gust since previous post-processing = last 3 h), tp, mucape, mx2t3, ptype
  sfc at window boundaries: sf
  sfc + pl 500 hPa every 6 h: 10u, 10v, u, v  -> 0-6 km bulk shear proxy
Everything is cropped to the region box right after decoding, so disk and memory stay small.
"""
from __future__ import annotations

import contextlib
import logging
import tempfile
import threading

from ecmwf_sources import FallbackClient
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from config import PTYPE_FREEZING
from fields import Grid, StepFields

LOG = logging.getLogger("outlook.ecmwf")
STEP_H = 3
SFC_EVERY_STEP = ["10fg", "tp", "mucape", "mx2t3", "ptype"]
OPTIONAL = {"mx2t3", "ptype", "sf"}       # missing at a step -> retry without them
SHEAR_SFC = ["10u", "10v"]
SHEAR_PL = ["u", "v"]
MAX_STEP = 144          # 3-hourly ENS steps are published up to +144 h for every cycle


def _eccodes():
    import eccodes  # noqa: imported lazily so offline tests run without ecCodes
    return eccodes


class Cropper:
    """Index selection from a global regular lat/lon message onto the region box."""

    def __init__(self, handle, bbox):
        ec = _eccodes()
        g = lambda k: ec.codes_get(handle, k)  # noqa: E731
        self.ni, self.nj = int(g("Ni")), int(g("Nj"))
        lat1, lat2 = float(g("latitudeOfFirstGridPointInDegrees")), float(g("latitudeOfLastGridPointInDegrees"))
        lon1 = float(g("longitudeOfFirstGridPointInDegrees"))
        dlon = float(g("iDirectionIncrementInDegrees"))
        lats = np.linspace(lat1, lat2, self.nj)
        lons = (lon1 + dlon * np.arange(self.ni) + 180.0) % 360.0 - 180.0
        lo0, la0, lo1, la1 = bbox
        self.rows = np.where((lats >= la0 - 1e-6) & (lats <= la1 + 1e-6))[0]
        cols = np.where((lons >= lo0 - 1e-6) & (lons <= lo1 + 1e-6))[0]
        self.cols = cols[np.argsort(lons[cols])]
        self.rows = self.rows[np.argsort(lats[self.rows])]      # south -> north
        self.lats, self.lons = lats[self.rows], lons[self.cols]

    def __call__(self, flat: np.ndarray) -> np.ndarray:
        if flat.size != self.ni * self.nj:
            raise RuntimeError(f"ECMWF-Feld mit {flat.size} Punkten passt nicht zum Gitter {self.nj}x{self.ni}")
        return flat.reshape(self.nj, self.ni)[np.ix_(self.rows, self.cols)].astype(np.float32)


def decode(path: Path, bbox, cropper=None):
    """-> ({shortName: {member: 2-D array}}, cropper)"""
    ec = _eccodes()
    out: dict = {}
    with open(path, "rb") as fh:
        while True:
            h = ec.codes_grib_new_from_file(fh)
            if h is None:
                break
            try:
                if cropper is None:
                    cropper = Cropper(h, bbox)
                name = str(ec.codes_get(h, "shortName"))
                member = 0
                with contextlib.suppress(Exception):
                    member = int(ec.codes_get(h, "number"))
                vals = np.asarray(ec.codes_get_values(h), dtype=np.float64)
                with contextlib.suppress(Exception):
                    if int(ec.codes_get(h, "bitmapPresent")):
                        vals[vals == float(ec.codes_get(h, "missingValue"))] = np.nan
                out.setdefault(name, {})[member] = cropper(vals)
            finally:
                ec.codes_release(h)
    return out, cropper


class EcmwfEnsSource:
    name = "ecmwf_ens"

    def __init__(self, region: dict):
        self.region = region
        self.cropper = None
        self.members = None
        self._local = threading.local()

    def _client(self):
        if not hasattr(self._local, "client"):
            self._local.client = FallbackClient()
        return self._local.client

    def _retrieve(self, **req):
        return self._client().retrieve(**req)

    def latest_run(self, needed_step: int) -> datetime:
        t = self._client().latest(stream="enfo", type="pf", param="10fg", step=needed_step)
        return t.replace(tzinfo=timezone.utc)

    # ---------------------------------------------------------------- steps
    @staticmethod
    def steps_for(run: datetime, windows) -> tuple[list[int], set[int]]:
        base = int((windows[0].start - run).total_seconds() // 3600)
        end = int((windows[-1].end - run).total_seconds() // 3600)
        end = min(end, MAX_STEP)
        steps = list(range(base, end + 1, STEP_H))
        bounds = {int((w.start - run).total_seconds() // 3600) for w in windows} | \
                 {min(int((w.end - run).total_seconds() // 3600), end) for w in windows}
        return steps, bounds

    def _fetch_step(self, run: datetime, step: int, boundary: bool, tmp: Path):
        sfc = list(SFC_EVERY_STEP)
        if boundary:
            sfc.append("sf")
        shear = step % 6 == 0
        if shear:
            sfc += SHEAR_SFC
        fields: dict = {}
        common = dict(date=run.strftime("%Y%m%d"), time=run.hour, stream="enfo", step=step)
        jobs = [("pf", "sfc", sfc), ("cf", "sfc", sfc)]
        if shear:
            jobs += [("pf", "pl", SHEAR_PL), ("cf", "pl", SHEAR_PL)]
        for typ, lev, params in jobs:
            target = tmp / f"s{step:03d}_{typ}_{lev}.grib2"
            req = dict(common, type=typ, param=params, target=str(target))
            if lev == "pl":
                req.update(levtype="pl", levelist=500)
            try:
                self._retrieve(**req)
            except Exception as exc:
                core = [p for p in params if p not in OPTIONAL]
                retried = False
                if lev == "sfc" and len(core) < len(params):
                    LOG.warning("+%dh %s: Abruf mit %s fehlgeschlagen (%s) – erneut ohne optionale Felder",
                                step, typ, params, exc)
                    try:
                        self._retrieve(**dict(req, param=core))
                        retried = True
                    except Exception as exc2:
                        exc = exc2
                if not retried:
                    if typ == "cf":          # control is optional, perturbed members are not
                        LOG.warning("Kontrolllauf +%dh fehlt (%s) – weiter mit 50 Membern", step, exc)
                        continue
                    raise
            dec, self.cropper = decode(target, self.region["bbox"], self.cropper)
            target.unlink(missing_ok=True)
            for name, members in dec.items():
                key = name if lev == "sfc" else f"{name}500"
                fields.setdefault(key, {}).update(members)
        return step, fields

    # ---------------------------------------------------------------- main
    def grid(self) -> Grid:
        return Grid(self.cropper.lats, self.cropper.lons)

    def stream(self, run: datetime, windows, workers: int = 3):
        steps, bounds = self.steps_for(run, windows)
        LOG.info("ECMWF ENS %s: %d Schritte (+%d…+%d h)", run.isoformat(), len(steps), steps[0], steps[-1])
        prev = {}
        shear = None
        with tempfile.TemporaryDirectory(prefix="outlook-ecmwf-") as td, \
                ThreadPoolExecutor(max_workers=workers) as pool:
            tmp = Path(td)
            for step, f in pool.map(lambda s: self._fetch_step(run, s, s in bounds, tmp), steps):
                if self.members is None:
                    self.members = sorted(f["10fg"].keys())
                    if len(self.members) < 40:
                        raise RuntimeError(f"Nur {len(self.members)} ENS-Member für +{step} h")
                    LOG.info("%d Member (%s)", len(self.members), "mit Kontrolllauf" if 0 in self.members else "ohne Kontrolllauf")
                arr = {k: self._stack(v) for k, v in f.items()}
                yield from self._to_step(run, step, arr, prev, bounds)
                if "u500" in arr and "10u" in arr:
                    shear = np.hypot(arr["u500"] - arr["10u"], arr["v500"] - arr["10v"])
                prev_shear = shear
                prev["tp"] = arr["tp"]
                if "sf" in arr:
                    prev["sf"] = arr["sf"]
                elif step in bounds:
                    prev.pop("sf", None)     # no baseline -> no snow total for the next day
                prev["shear"] = prev_shear

    def _stack(self, members: dict) -> np.ndarray:
        shape = next(iter(members.values())).shape
        out = np.full((len(self.members),) + shape, np.nan, dtype=np.float32)
        for i, m in enumerate(self.members):
            if m in members:
                out[i] = members[m]
        return out

    def _to_step(self, run, step, a, prev, bounds):
        if "tp" not in prev:            # first step only provides the baseline accumulations
            return
        precip = np.clip((a["tp"] - prev["tp"]) * 1000.0, 0, None)
        ptype = a.get("ptype")
        freezing = None
        if ptype is not None:
            fz = np.isin(np.nan_to_num(ptype, nan=-1).round().astype(int), PTYPE_FREEZING)
            freezing = np.where(fz, precip, 0.0).astype(np.float32)
        snow = None
        if "sf" in a and "sf" in prev:
            snow = np.clip((a["sf"] - prev["sf"]) * 1000.0, 0, None)   # mm w.e. ≈ cm fresh snow (10:1)
        shear = None
        if "u500" in a and "10u" in a:
            shear = np.hypot(a["u500"] - a["10u"], a["v500"] - a["10v"])
        elif prev.get("shear") is not None:
            shear = prev["shear"]
        yield StepFields(
            valid_end=run + timedelta(hours=step), hours=STEP_H,
            gust=a.get("10fg"), precip=precip, snow=snow, freezing=freezing,
            tmax=(a["mx2t3"] - 273.15) if "mx2t3" in a else None,
            cape=a.get("mucape"), shear=shear,
        )
