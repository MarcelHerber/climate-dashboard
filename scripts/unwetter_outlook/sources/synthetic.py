"""Synthetic ensemble for offline tests and page previews (no network).

A Europe-wide scene with a windstorm over the North Sea, a severe-convection setup over
France, heavy rain in northern Italy, snow in the Alps/Scandinavia, freezing rain in eastern
France and heat in southern Spain. Each member shifts and scales the features randomly,
so probabilities have realistic gradients.
"""
from __future__ import annotations

from datetime import timedelta

import numpy as np

from fields import Grid, StepFields


def _blob(LAT, LON, lat0, lon0, rlat, rlon, angle=0.0):
    a = np.deg2rad(angle)
    x, y = LON - lon0, LAT - lat0
    xr, yr = x * np.cos(a) + y * np.sin(a), -x * np.sin(a) + y * np.cos(a)
    return np.exp(-((xr / rlon) ** 2 + (yr / rlat) ** 2))


class SyntheticSource:
    name = "synthetic"

    def __init__(self, region: dict, members: int = 30, step_h: int = 3, seed: int = 7):
        lo0, la0, lo1, la1 = region["bbox"]
        d = region.get("grid_step", 0.25)
        self.lats = np.arange(la0, la1 + d / 2, d)
        self.lons = np.arange(lo0, lo1 + d / 2, d)
        self.n, self.step_h = members, step_h
        self.rng = np.random.default_rng(seed)

    def grid(self) -> Grid:
        return Grid(self.lats, self.lons)

    def stream(self, run, windows):
        LON, LAT = np.meshgrid(self.lons, self.lats)
        n = self.n
        jit = self.rng.normal(size=(n, 12))
        t = windows[0].start
        k = 0
        while t < windows[-1].end:
            t_end = t + timedelta(hours=self.step_h)
            day = (t - windows[0].start).days
            hr = t_end.hour
            diurnal = max(0.0, np.sin(np.pi * ((hr - 9) % 24) / 12)) if 9 <= hr <= 21 else 0.0
            gust = np.empty((n,) + LAT.shape, np.float32)
            precip, cape, shear = (np.empty_like(gust) for _ in range(3))
            snow, frz, tmax = (np.empty_like(gust) for _ in range(3))
            for m in range(n):
                j = jit[m]
                drift = 2.5 * day   # features move east day by day
                storm = _blob(LAT, LON, 56 + j[0], 3 + drift + 2 * j[1], 3.5, 7, 20)
                gust[m] = 9 + 25 * storm * (0.85 + 0.15 * j[2])
                conv = _blob(LAT, LON, 46.5 + 1.2 * j[3], 2 + drift + 1.5 * j[4], 2.2, 4.5, -30)
                cape[m] = 2600 * conv * diurnal * (0.8 + 0.25 * j[5])
                shear[m] = 8 + 16 * _blob(LAT, LON, 47 + j[3], 1 + drift, 5, 8)
                rain = _blob(LAT, LON, 45.6 + 0.6 * j[6], 9.5 + drift * 0.3 + j[7], 1.3, 2.5)
                precip[m] = 9 * rain * (1 + 0.3 * j[8]) + 4 * conv * diurnal + 1.5 * storm
                sn = _blob(LAT, LON, 46.6, 10.5, 1.0, 2.5) + _blob(LAT, LON, 63 + j[9], 14, 2, 3)
                snow[m] = 3.5 * sn * (1 + 0.3 * j[9])
                frz[m] = 0.9 * _blob(LAT, LON, 48.2 + 0.5 * j[10], 6.5 + drift, 0.8, 1.6) * (1 + 0.4 * j[10])
                heat = _blob(LAT, LON, 37.8, -4.5 + 0.8 * j[11], 1.8, 3)
                tmax[m] = 24 + 18 * heat * (0.9 + 0.1 * j[11]) - 0.6 * np.clip(LAT - 37, 0, None) + 6 * diurnal
            precip = np.clip(precip + self.rng.gamma(0.5, 0.3, precip.shape), 0, None)
            yield StepFields(valid_end=t_end, hours=self.step_h, gust=gust, precip=precip,
                             snow=np.clip(snow, 0, None), freezing=np.clip(frz, 0, None),
                             tmax=tmax, cape=np.clip(cape, 0, None), shear=shear)
            t = t_end
            k += 1
