"""Source-independent containers.

A *source* (ECMWF ENS, ICON-D2-EPS, synthetic …) delivers a stream of
``StepFields`` – one per forecast interval – already cropped to the region's
regular lat/lon grid and converted to common units. ``DayAccumulator``
reduces those to one set of per-member daily fields, which the hazard
engine turns into probabilities.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

import numpy as np

from config import THUNDER, CONVECTIVE


@dataclass
class Grid:
    lats: np.ndarray          # 1-D ascending (south -> north)
    lons: np.ndarray          # 1-D ascending (west -> east)
    land: Optional[np.ndarray] = None   # bool (ny, nx), True = land

    @property
    def shape(self):
        return (self.lats.size, self.lons.size)

    @property
    def dlat(self):
        return float(abs(self.lats[1] - self.lats[0]))

    @property
    def dlon(self):
        return float(abs(self.lons[1] - self.lons[0]))


@dataclass
class StepFields:
    """All arrays have shape (members, ny, nx); None = not available."""
    valid_end: datetime            # end of the interval (UTC)
    hours: float                   # interval length
    gust: Optional[np.ndarray] = None          # max gust in interval, m/s
    precip: Optional[np.ndarray] = None        # mm in interval
    snow: Optional[np.ndarray] = None          # cm fresh snow in interval
    freezing: Optional[np.ndarray] = None      # mm freezing precip in interval
    tmax: Optional[np.ndarray] = None          # °C, max in interval
    cape: Optional[np.ndarray] = None          # J/kg (MUCAPE / MLCAPE)
    shear: Optional[np.ndarray] = None         # 0-6 km (10 m–500 hPa) bulk shear, m/s
    lightning: Optional[np.ndarray] = None     # bool, explicit lightning signal (e.g. LPI)
    hail: Optional[np.ndarray] = None          # max hail diameter, mm (if model provides it)


@dataclass
class DayWindow:
    index: int                     # 1-based outlook day
    start: datetime
    end: datetime
    hours_covered: float = 24.0    # < 24 if the model run ends inside the window

    def contains_interval_end(self, t: datetime) -> bool:
        return self.start < t <= self.end

    def label(self) -> str:
        return f"Tag {self.index}"


def day_windows(run_time: datetime, n_days: int, start_hour: int,
                min_lead_h: float = 5.0) -> list[DayWindow]:
    """First window starts at the first `start_hour` UTC that is at least
    `min_lead_h` after the model run (00z run -> today 06z, 12z -> tomorrow 06z)."""
    first = run_time.replace(hour=start_hour, minute=0, second=0, microsecond=0)
    while first < run_time + timedelta(hours=min_lead_h):
        first += timedelta(days=1)
    return [DayWindow(i + 1, first + timedelta(days=i), first + timedelta(days=i + 1))
            for i in range(n_days)]


@dataclass
class DayAccumulator:
    window: DayWindow
    n_members: int
    shape: tuple
    hours_covered: float = 0.0
    arrays: dict = field(default_factory=dict)

    def _get(self, name, fill, dtype=np.float32):
        if name not in self.arrays:
            self.arrays[name] = np.full((self.n_members,) + tuple(self.shape), fill, dtype=dtype)
        return self.arrays[name]

    def add(self, s: StepFields):
        if not self.window.contains_interval_end(s.valid_end):
            return
        self.hours_covered += s.hours
        if s.gust is not None:
            np.maximum(self._get("wind_max", 0.0), s.gust, out=self.arrays["wind_max"])
        if s.precip is not None:
            self._get("rain", 0.0)[:] += np.clip(s.precip, 0, None)
        if s.snow is not None:
            self._get("snow", 0.0)[:] += np.clip(s.snow, 0, None)
        if s.freezing is not None:
            self._get("ice", 0.0)[:] += np.clip(s.freezing, 0, None)
        if s.tmax is not None:
            np.maximum(self._get("tmax", -99.0), s.tmax, out=self.arrays["tmax"])
        if s.hail is not None:
            np.maximum(self._get("hail_max", 0.0), s.hail, out=self.arrays["hail_max"])

        # --- convective proxies (need CAPE + precip, optional shear) -------------
        if s.cape is not None and s.precip is not None:
            p3 = s.precip * (3.0 / max(s.hours, 1e-6))   # normalise to mm / 3 h
            thunder = (s.cape >= THUNDER["cape_min"]) & (p3 >= THUNDER["precip3h_min"])
            if s.lightning is not None:
                thunder = thunder | s.lightning
            self._get("thunder", False, bool)[:] |= thunder

            sev = np.zeros_like(thunder)
            ext = np.zeros_like(thunder)
            if s.shear is not None:
                wms = np.sqrt(2.0 * np.clip(s.cape, 0, None)) * s.shear
                sev |= wms >= CONVECTIVE["wmaxshear_severe"]
                ext |= (wms >= CONVECTIVE["wmaxshear_extreme"]) & (s.cape >= CONVECTIVE["cape_extreme_min"])
            if s.gust is not None:
                sev |= s.gust >= CONVECTIVE["gust_severe"]
            sev |= p3 >= CONVECTIVE["precip3h_severe"]
            if s.hail is not None:
                sev |= s.hail >= 20.0
                ext |= s.hail >= 50.0
            self._get("conv_sev", False, bool)[:] |= thunder & sev
            self._get("conv_ext", False, bool)[:] |= thunder & ext
        elif s.lightning is not None:
            self._get("thunder", False, bool)[:] |= s.lightning
