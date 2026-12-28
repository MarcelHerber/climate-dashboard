"""Laufendes Kalenderjahr aus vollständigen Monatsfeldern und dem aktuellen Teilmonat."""
from __future__ import annotations

import calendar
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np


def completed_totals(fields, years, months, shape):
    """Temperatur-Tagessummen und Niederschlagssummen über die Jahre."""
    heat = np.zeros(shape, dtype=float)
    rain = np.zeros(shape, dtype=float)
    days = 0
    for year in years:
        for month in months:
            if (year, month) not in fields:
                raise ValueError(f"ERA5-Land: Monatsfeld {year}-{month:02d} fehlt")
            t, p = fields[year, month]
            if t.shape != shape or p.shape != shape:
                raise ValueError("Falsche Rastergröße im Jahresverlauf")
            count = calendar.monthrange(year, month)[1]
            # read_monthly_fields liefert bereits Monatssummen in mm.
            heat += t * count
            rain += p
            days += count
    return heat, rain, days


def year_fields(end, partial, totals):
    """Ein Tagesgewicht pro Temperaturwert, eine Summe pro Jahr, inklusive Schalttage."""
    t, t_ref, p, p_ref = partial
    heat, rain, days, ref_heat, ref_rain, ref_days, n = totals
    if days + end.day != end.timetuple().tm_yday:
        raise ValueError("Unvollständiges Kalenderjahr")
    return ((heat + t * end.day) / (days + end.day),
            (ref_heat + t_ref * (n * end.day)) / (ref_days + n * end.day),
            rain + p, ref_rain / n + p_ref)


def load_totals(client, end, lat, lon, *, cache_dir, ref_years, request, read, force):
    months = list(range(1, end.month))
    shape = (len(lat), len(lon))
    if not months:
        return 0., 0., 0, 0., 0., 0, len(ref_years)
    # Nur die vier Summen dauerhaft zwischenspeichern, keine NetCDF-Jahrzehnte.
    folder = cache_dir / "year_to_date"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{end:%Y-%m}_{ref_years[0]}_{ref_years[-1]}.npz"
    keys = ("heat", "rain", "days", "ref_heat", "ref_rain", "ref_days")
    if path.exists() and not force:
        with np.load(path, allow_pickle=False) as cache:
            if np.array_equal(lat, cache["lat"]) and np.array_equal(lon, cache["lon"]):
                return (*[cache[k] for k in keys], len(ref_years))

    def load(years):
        with TemporaryDirectory(dir=cache_dir) as tmp:
            target = Path(tmp) / "monthly.nc"
            request(client, years, months, target,
                    f"Jahresverlauf {years[0]}–{years[-1]}, Monate 01–{months[-1]:02d}")
            mlat, mlon, fields = read(target)
            if not (np.allclose(lat, mlat) and np.allclose(lon, mlon)):
                raise ValueError("Unterschiedliche Tages- und Monatsraster im Jahresverlauf")
            return completed_totals(fields, years, months, shape)

    current = load([end.year])
    ref_heat, ref_rain, ref_days = np.zeros(shape), np.zeros(shape), 0
    for i in range(0, len(ref_years), 10):
        heat, rain, days = load(ref_years[i:i + 10])
        ref_heat += heat
        ref_rain += rain
        ref_days += days
    totals = (*current, ref_heat, ref_rain, ref_days)
    np.savez_compressed(path, lat=lat, lon=lon, **dict(zip(keys, totals)))
    return (*totals, len(ref_years))
