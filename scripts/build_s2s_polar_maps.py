#!/usr/bin/env python3
"""ECMWF-S2S-Polarwirbelkarten: 10-hPa-Temperaturanomalie und Geopotenzial, Tag 0–46.

Quelle der Prognose: ECMWF IFS Sub-seasonal im S2S-Datensatz (ECDS, CC BY 4.0), 00-UTC-Lauf,
Kontrolllauf + 100 Störläufe, 1,5°-Gitter, freigegeben nach etwa 48 Stunden. Gezeigt wird das
Ensemblemittel.

Referenz der Anomalie: ERA5 1991–2020, 00 UTC, 10 hPa, auf dasselbe 1,5°-Gitter. Der Jahresgang
wird je Gitterpunkt mit vier Harmonischen geglättet (Kleinste-Quadrate-Anpassung über alle
30 Jahre). Die Klimatologie wird jahresweise und wiederaufnehmbar aufgebaut: Gespeichert werden
nur die Normalgleichungen (XᵀX, XᵀY) und Monatssummen zur Kontrolle.

    --climatology   ERA5-Jahre abrufen, bis die Referenz vollständig ist (Zeitbudget)
    --forecast      neuesten freigegebenen S2S-Lauf abrufen und Karten zeichnen
"""
from __future__ import annotations

import argparse
import calendar
import io
import json
import math
import os
import shutil
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

GRAVITY = 9.80665
RES = 1.5
LATS = np.round(np.arange(90.0, 15.0 - 1e-6, -RES), 3)          # 90 … 15 °N, 51 Breiten
LONS = np.round(np.arange(0.0, 360.0 - 1e-6, RES), 3)            # 0 … 358,5 °E, 240 Längen
SHAPE = (LATS.size, LONS.size)
HARMONICS = 4
REF_YEARS = tuple(range(1991, 2021))
STEPS = list(range(0, 1105, 24))                                  # Tag 0 … 46
MEMBERS = 101
KEEP_RUNS = 2
PROVIDER = "ECMWF IFS Sub-seasonal (S2S)"
SOURCE_URL = "https://ecds.ecmwf.int/datasets/s2s-forecasts"
CLIM_FILE = "era5_10hpa_1991_2020.npz"
STATE_FILE = "state.npz"
T_RANGE = (160.0, 290.0)          # K, 10 hPa
Z_RANGE = (24000.0, 34500.0)      # gpm, 10 hPa
PRODUCT = "t10_anom"


# ------------------------------------------------------------------ Gitter und Basis

def basis(days) -> np.ndarray:
    """Harmonische Basis je Tag (00 UTC): [1, cos kθ, sin kθ …], θ = 2π (Tag des Jahres − 1)/Jahreslänge."""
    rows = []
    for d in days:
        n = 366 if calendar.isleap(d.year) else 365
        theta = 2 * math.pi * (d.timetuple().tm_yday - 1) / n
        row = [1.0]
        for k in range(1, HARMONICS + 1):
            row += [math.cos(k * theta), math.sin(k * theta)]
        rows.append(row)
    return np.asarray(rows, dtype=float)


def grid_index(lats, lons):
    """Quellindex je Zelle des festen Gitters (erstes Vorkommen) und doppelte Punkte (Index, Erstindex).

    Längen dürfen −180…180 oder 0…360 laufen; Punkte südlich 15° N werden ignoriert."""
    lats = np.asarray(lats, dtype=float).ravel()
    lons = np.asarray(lons, dtype=float).ravel()
    if lats.size != lons.size:
        raise ValueError("Breiten und Längen passen nicht zusammen")
    src = np.flatnonzero((lats >= LATS[-1] - 1e-3) & (lats <= 90 + 1e-3))
    fi = (90.0 - lats[src]) / RES
    fj = np.mod(lons[src], 360.0) / RES
    if not (np.allclose(fi, np.round(fi), atol=2e-3) and np.allclose(fj, np.round(fj), atol=2e-3)):
        raise ValueError("Gitter ist kein 1,5°-Gitter")
    flat = np.round(fi).astype(int) * LONS.size + np.round(fj).astype(int) % LONS.size
    order = np.argsort(flat, kind="stable")
    flat_sorted, src_sorted = flat[order], src[order]
    first = np.r_[True, flat_sorted[1:] != flat_sorted[:-1]]
    index = np.full(LATS.size * LONS.size, -1)
    index[flat_sorted[first]] = src_sorted[first]
    if (index < 0).any():
        raise ValueError(f"Gitter unvollständig: {int((index < 0).sum())} Punkte fehlen")
    dup = np.flatnonzero(~first)
    dups = (src_sorted[dup], index[flat_sorted[dup]])
    return index.reshape(SHAPE), dups


def regrid(values, index, dups):
    values = np.asarray(values, dtype=float)
    flat = values.reshape(values.shape[:-1] + (-1,)) if values.ndim > 1 else values
    if dups[0].size and not np.allclose(flat[..., dups[0]], flat[..., dups[1]], atol=1e-3):
        raise ValueError("Doppelte Gitterpunkte mit verschiedenen Werten")
    return flat[..., index]


def canonical(lats, lons, values) -> np.ndarray:
    """Punktwerte (beliebige Reihenfolge) auf das feste Gitter legen."""
    index, dups = grid_index(lats, lons)
    values = np.asarray(values, dtype=float).ravel()
    if values.size != np.asarray(lats).size:
        raise ValueError("Koordinaten und Werte passen nicht zusammen")
    return regrid(values, index, dups)


def check_range(field, lo, hi, what):
    if not np.isfinite(field).all() or field.min() < lo or field.max() > hi:
        raise ValueError(f"{what} außerhalb {lo}–{hi}: {np.nanmin(field):.1f}…{np.nanmax(field):.1f}")


# ------------------------------------------------------------- ERA5-Klimatologie

def empty_state():
    k = 1 + 2 * HARMONICS
    p = LATS.size * LONS.size
    return {"xtx": np.zeros((k, k)), "xty_t": np.zeros((k, p)), "xty_z": np.zeros((k, p)),
            "msum_t": np.zeros((12, p)), "msum_z": np.zeros((12, p)), "mcount": np.zeros(12),
            "years": np.zeros(0, dtype=int)}


def load_state(folder: Path):
    path = folder / STATE_FILE
    if not path.is_file():
        return empty_state()
    with np.load(path) as data:
        state = {k: data[k].copy() for k in data.files}
    ref = empty_state()
    for key, value in ref.items():
        if key not in state or (key != "years" and state[key].shape != value.shape):
            raise ValueError(f"Klimatologie-Zwischenstand passt nicht ({key}); bitte neu aufbauen")
    return state


def save_state(folder: Path, state):
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / (STATE_FILE + ".tmp.npz")
    np.savez_compressed(tmp, **state)
    tmp.replace(folder / STATE_FILE)


def accumulate_year(state, year, days, temps, heights):
    """Ein vollständiges ERA5-Jahr (00 UTC) in die Normalgleichungen aufnehmen."""
    expected = [date(year, 1, 1) + timedelta(days=i) for i in range(366 if calendar.isleap(year) else 365)]
    if list(days) != expected:
        raise ValueError(f"ERA5 {year}: Tage unvollständig ({len(days)} statt {len(expected)})")
    if int(year) in set(int(y) for y in state["years"]):
        raise ValueError(f"ERA5 {year} ist bereits enthalten")
    t = np.asarray(temps, dtype=float).reshape(len(days), -1)
    z = np.asarray(heights, dtype=float).reshape(len(days), -1)
    check_range(t, *T_RANGE, f"ERA5 {year} Temperatur")
    check_range(z, *Z_RANGE, f"ERA5 {year} Geopotenzial")
    x = basis(days)
    state["xtx"] += x.T @ x
    state["xty_t"] += x.T @ t
    state["xty_z"] += x.T @ z
    months = np.array([d.month - 1 for d in days])
    for m in range(12):
        sel = months == m
        state["msum_t"][m] += t[sel].sum(axis=0)
        state["msum_z"][m] += z[sel].sum(axis=0)
        state["mcount"][m] += sel.sum()
    state["years"] = np.array(sorted(set(int(y) for y in state["years"]) | {int(year)}), dtype=int)


def finalize(state):
    """Harmonische Koeffizienten lösen und gegen die rohen Monatsmittel prüfen."""
    if set(int(y) for y in state["years"]) != set(REF_YEARS):
        raise ValueError("Klimatologie noch unvollständig")
    coef_t = np.linalg.solve(state["xtx"], state["xty_t"])
    coef_z = np.linalg.solve(state["xtx"], state["xty_z"])
    month_basis = np.zeros((12, coef_t.shape[0]))
    counts = np.zeros(12)
    for year in REF_YEARS:
        days = [date(year, 1, 1) + timedelta(days=i) for i in range(366 if calendar.isleap(year) else 365)]
        x = basis(days)
        for m in range(12):
            sel = np.array([d.month - 1 == m for d in days])
            month_basis[m] += x[sel].sum(axis=0)
            counts[m] += sel.sum()
    month_basis /= counts[:, None]
    raw_t = state["msum_t"] / state["mcount"][:, None]
    raw_z = state["msum_z"] / state["mcount"][:, None]
    diff_t = float(np.abs(month_basis @ coef_t - raw_t).max())
    diff_z = float(np.abs(month_basis @ coef_z - raw_z).max())
    if diff_t > 3.0 or diff_z > 300.0:
        raise ValueError(f"Glättung weicht zu stark ab (T {diff_t:.2f} K, Z {diff_z:.0f} gpm)")
    return coef_t, coef_z, {"max_monthly_deviation_k": round(diff_t, 3),
                            "max_monthly_deviation_gpm": round(diff_z, 1)}


def era5_request(year):
    return {"product_type": ["reanalysis"], "variable": ["temperature", "geopotential"],
            "year": [str(year)], "month": [f"{m:02d}" for m in range(1, 13)],
            "day": [f"{d:02d}" for d in range(1, 32)], "time": ["00:00"], "pressure_level": ["10"],
            "area": [90, -180, 15, 180], "grid": [RES, RES],
            "data_format": "netcdf", "download_format": "unarchived"}


def read_era5(path, year):
    import xarray as xr
    with xr.open_dataset(path) as ds:
        out = {}
        for name, long_name in (("t", "temperature"), ("z", "geopotential")):
            var = ds[name] if name in ds.data_vars else ds[long_name]
            for dim in ("expver", "number"):
                if dim in var.dims:
                    parts = [var.isel({dim: i}, drop=True) for i in range(var.sizes[dim])]
                    var = parts[0]
                    for part in parts[1:]:
                        var = var.combine_first(part)
            for dim in ("pressure_level", "level", "isobaricInhPa"):
                if dim in var.dims:
                    if var.sizes[dim] != 1 or float(var[dim].values[0]) != 10.0:
                        raise ValueError("ERA5 liefert nicht genau 10 hPa")
                    var = var.isel({dim: 0})
            tdim = next(d for d in ("valid_time", "time") if d in var.dims)
            var = var.transpose(tdim, "latitude", "longitude")
            times = [np.datetime64(t, "s").astype(datetime) for t in var[tdim].values]
            if any(t.hour or t.minute for t in times):
                raise ValueError("ERA5 liefert nicht nur 00 UTC")
            lat2, lon2 = np.meshgrid(var["latitude"].values, var["longitude"].values, indexing="ij")
            index, dups = grid_index(lat2, lon2)
            fields = regrid(var.values.reshape(len(times), -1), index, dups)
            out[name] = ([t.date() for t in times], fields)
    days_t, t = out["t"]
    days_z, z = out["z"]
    if days_t != days_z:
        raise ValueError("ERA5 Temperatur und Geopotenzial mit verschiedenen Tagen")
    return days_t, t, z / GRAVITY


def build_climatology(folder: Path, budget_minutes=200, client=None):
    """Fehlende ERA5-Jahre abrufen; bei Vollständigkeit die Koeffizienten schreiben. Rückgabe: fertig?"""
    if (folder / CLIM_FILE).is_file():
        return True
    state = load_state(folder)
    start, processed = time.monotonic(), 0
    for year in REF_YEARS:
        if year in set(int(y) for y in state["years"]):
            continue
        if processed and (time.monotonic() - start) / 60 > budget_minutes:
            print(f"Zeitbudget erreicht; {len(state['years'])}/30 Jahre", flush=True)
            break
        if client is None:
            import cdsapi
            client = cdsapi.Client(url="https://cds.climate.copernicus.eu/api", key=os.environ["CDSAPI_KEY"],
                                   quiet=True, progress=False)
        with tempfile.TemporaryDirectory(prefix="era5-10hpa-") as tmp:
            target = Path(tmp) / f"era5_{year}.nc"
            print(f"ERA5 {year} …", flush=True)
            client.retrieve("reanalysis-era5-pressure-levels", era5_request(year), str(target))
            days, t, z = read_era5(target, year)
        accumulate_year(state, year, days, t, z)
        save_state(folder, state)
        processed += 1
        print(f"ERA5 {year} aufgenommen ({len(state['years'])}/30)", flush=True)
    if set(int(y) for y in state["years"]) != set(REF_YEARS):
        return False
    coef_t, coef_z, diag = finalize(state)
    np.savez_compressed(folder / CLIM_FILE, coef_t=coef_t.astype(np.float32), coef_z=coef_z.astype(np.float32),
                        lats=LATS, lons=LONS, harmonics=np.array(HARMONICS))
    meta = {"schema": 1, "complete": True, "source": "ERA5 reanalysis-era5-pressure-levels (Copernicus C3S)",
            "period": "1991-2020", "time_utc": "00:00", "level_hpa": 10, "grid_deg": RES,
            "harmonics": HARMONICS, "variables": ["temperature_K", "geopotential_height_gpm"], **diag,
            "built_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (folder / "climatology.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    (folder / STATE_FILE).unlink(missing_ok=True)
    print(f"Klimatologie fertig: {diag}", flush=True)
    return True


def load_climatology(folder: Path):
    with np.load(folder / CLIM_FILE) as data:
        if not (np.allclose(data["lats"], LATS) and np.allclose(data["lons"], LONS)
                and int(data["harmonics"]) == HARMONICS):
            raise ValueError("Klimatologie-Gitter passt nicht")
        return data["coef_t"].astype(float), data["coef_z"].astype(float)


def climate_fields(coef, day):
    return (basis([day]) @ coef).reshape(SHAPE)


# --------------------------------------------------------------------- S2S-Lauf

def s2s_request(cycle, perturbed, variable):
    return dict(origin="ecmwf", year=cycle.strftime("%Y"), month=cycle.strftime("%m"), day=cycle.strftime("%d"),
                time="00:00", level_type="pressure", level_value=["10_hpa"], variable=[variable],
                forecast_type="perturbed_forecast" if perturbed else "control_forecast",
                leadtime_hour=[str(h) for h in STEPS], data_format="grib", area=[90, -180, 15, 180])


def grib_records(path, cycle, perturbed):
    """(Kurzname, Schritt in h, Mitglied, Feld auf dem festen Gitter) je GRIB-Nachricht, mit Prüfung."""
    import eccodes
    mapping = None
    with open(path, "rb") as stream:
        while (gid := eccodes.codes_grib_new_from_file(stream)) is not None:
            try:
                get = lambda k: eccodes.codes_get(gid, k)  # noqa: E731
                if get("typeOfLevel") != "isobaricInhPa" or int(get("level")) != 10:
                    raise ValueError("S2S-Nachricht nicht auf 10 hPa")
                if int(get("dataDate")) != int(cycle.strftime("%Y%m%d")) or int(get("dataTime")) != 0:
                    raise ValueError("S2S-Nachricht mit falschem Lauf")
                if get("stepType") != "instant":
                    raise ValueError("S2S-Nachricht ist kein Momentanwert")
                member = int(get("number")) if perturbed else 0
                if perturbed and not 1 <= member < MEMBERS:
                    raise ValueError(f"Unerwartete Mitgliedsnummer {member}")
                key = (get("Ni"), get("Nj"), get("latitudeOfFirstGridPointInDegrees"),
                       get("longitudeOfFirstGridPointInDegrees"))
                if mapping is None or mapping[0] != key:
                    lats = eccodes.codes_get_array(gid, "latitudes")
                    lons = eccodes.codes_get_array(gid, "longitudes")
                    mapping = (key, *grid_index(lats, lons))
                values = eccodes.codes_get_values(gid)
                yield get("shortName"), int(get("endStep")), member, regrid(values, mapping[1], mapping[2])
            finally:
                eccodes.codes_release(gid)


def ensemble_means(records):
    """Ensemblemittel je Schritt für T (K) und Z (gpm); verlangt alle 101 Mitglieder je Schritt."""
    sums = {"t": np.zeros((len(STEPS),) + SHAPE), "z": np.zeros((len(STEPS),) + SHAPE)}
    seen = {"t": [set() for _ in STEPS], "z": [set() for _ in STEPS]}
    index = {h: i for i, h in enumerate(STEPS)}
    for name, step, member, field in records:
        var = {"t": "t", "gh": "z"}.get(name)
        if var is None or step not in index:
            raise ValueError(f"Unerwartete S2S-Nachricht {name} +{step} h")
        i = index[step]
        if member in seen[var][i]:
            raise ValueError(f"Mitglied {member} doppelt ({name} +{step} h)")
        if var == "t":
            check_range(field, *T_RANGE, f"S2S Temperatur +{step} h")
        else:
            check_range(field, *Z_RANGE, f"S2S Geopotenzial +{step} h")
        seen[var][i].add(member)
        sums[var][i] += field
    for var in ("t", "z"):
        for i, members in enumerate(seen[var]):
            if members != set(range(MEMBERS)):
                raise ValueError(f"S2S {var} +{STEPS[i]} h: {len(members)} von {MEMBERS} Mitgliedern")
    return sums["t"] / MEMBERS, sums["z"] / MEMBERS


def retrieve_run(cycle, client=None):
    if client is None:
        import cdsapi
        client = cdsapi.Client(url="https://ecds.ecmwf.int/api", key=os.environ["CDSAPI_KEY"], timeout=120, quiet=True)
    with tempfile.TemporaryDirectory(prefix="s2s-10hpa-") as tmp:
        files = []
        for variable in ("temperature", "geopotential_height"):
            for perturbed in (False, True):
                target = Path(tmp) / f"{variable}_{'pf' if perturbed else 'cf'}.grib"
                print(f"S2S {cycle:%Y-%m-%d} {variable} {'Störläufe' if perturbed else 'Kontrolllauf'} …", flush=True)
                client.retrieve("s2s-forecasts", s2s_request(cycle, perturbed, variable), str(target))
                files.append((target, perturbed))

        def records():
            for f, perturbed in files:
                yield from grib_records(f, cycle, perturbed)
        return ensemble_means(records())


def u60_means(u60_dir: Path | None, cycle):
    """Mittlerer Zonalwind 60° N / 10 hPa aus dem vorhandenen S2S-U60-Archiv desselben Laufs."""
    if not u60_dir:
        return None
    path = Path(u60_dir) / "runs" / f"{cycle:%Y%m%d}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("cycle_utc") != cycle.strftime("%Y-%m-%dT00:00:00Z") or data.get("forecast_step_hours") != STEPS:
            return None
        members = list(data["members"].values())
        if len(members) != MEMBERS or any(len(v) != len(STEPS) for v in members):
            return None
        return [round(float(np.mean([m[i] for m in members])), 1) for i in range(len(STEPS))]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


# ------------------------------------------------------------------- Kennzahlen

def cap_mean(field, south=60.0):
    sel = LATS >= south
    w = np.cos(np.deg2rad(LATS[sel]))
    return float((field[sel].mean(axis=1) * w).sum() / w.sum())


def extremum(field, kind, south=40.0):
    sel = np.flatnonzero(LATS >= south)
    part = field[sel]
    flat = int(np.argmin(part) if kind == "min" else np.argmax(part))
    i, j = divmod(flat, LONS.size)
    lon = float(LONS[j]) if LONS[j] <= 180 else float(LONS[j] - 360)
    return {"dam": round(float(part[i, j]) / 10, 1), "lat": float(LATS[sel][i]), "lon": lon}


# ----------------------------------------------------------------------- Karte

def colormap():
    from matplotlib.colors import LinearSegmentedColormap
    anchors = [(-24, "#16c2ae"), (-19, "#b43cd4"), (-14, "#7128b8"), (-9, "#3157d6"), (-4, "#8fb7ef"),
               (-1, "#f3f7fc"), (1, "#fffaf0"), (4, "#ffe08a"), (8, "#f59a3c"), (12, "#d7301f"),
               (16, "#7f1d1d"), (19, "#3a2626"), (22, "#a8627f"), (24, "#f5bad2")]
    return LinearSegmentedColormap.from_list("t10anom", [((v + 24) / 48, c) for v, c in anchors])


def render(dest: Path, anomaly, height_dam, *, cycle, step, valid, u60=None, cap=None, low=None, high=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.path as mpath
    import matplotlib.patheffects as pe
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    from cartopy.util import add_cyclic_point
    from PIL import Image

    anom_c, lon_c = add_cyclic_point(anomaly, coord=LONS)
    hgt_c, _ = add_cyclic_point(height_dam, coord=LONS)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig = plt.figure(figsize=(8.6, 9.6), dpi=110, facecolor="white")
    ax = fig.add_axes([.06, .145, .88, .695], projection=ccrs.NorthPolarStereo())
    ax.set_extent([-180, 180, 20, 90], crs=ccrs.PlateCarree())
    theta = np.linspace(0, 2 * np.pi, 200)
    ax.set_boundary(mpath.Path(np.column_stack([.5 + .5 * np.sin(theta), .5 + .5 * np.cos(theta)])),
                    transform=ax.transAxes)
    kw = {"transform": ccrs.PlateCarree()}
    levels = np.arange(-24, 25, 2)
    shade = ax.contourf(lon_c, LATS, np.clip(anom_c, -30, 30), levels=levels, cmap=colormap(),
                        extend="both", **kw)
    lo = math.floor(np.nanmin(hgt_c) / 16) * 16
    hi = math.ceil(np.nanmax(hgt_c) / 16) * 16
    thin = [v for v in range(lo, hi + 1, 16) if v % 64]
    thick = [v for v in range(lo, hi + 1, 16) if v % 64 == 0]
    if thin:
        ax.contour(lon_c, LATS, hgt_c, levels=thin, colors="#1e293b", linewidths=.45, alpha=.55, **kw)
    if thick:
        cs = ax.contour(lon_c, LATS, hgt_c, levels=thick, colors="#0f172a", linewidths=1.05, **kw)
        labels = ax.clabel(cs, inline=True, fontsize=7.5, fmt="%d")
        for t in labels:
            t.set_path_effects([pe.withStroke(linewidth=2.2, foreground="white")])
    import warnings
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", category=Warning)
            ax.coastlines(resolution="110m", linewidth=.7, color="#111827")
            ax.add_feature(cfeature.BORDERS.with_scale("110m"), linewidth=.35, edgecolor="#374151", alpha=.6)
            fig.canvas.draw()
    except Exception as exc:  # Dekoration darf eine gültige Karte nicht verhindern
        print(f"INFO: Küstenlinien nicht verfügbar: {exc}", flush=True)
    ax.gridlines(crs=ccrs.PlateCarree(), linewidth=.4, color="#475569", alpha=.35, linestyle="--",
                 xlocs=np.arange(-180, 180, 30), ylocs=[30, 45, 60, 75])
    halo = [pe.withStroke(linewidth=3, foreground="white")]
    for mark, color, info in (("T", "#1d4ed8", low), ("H", "#b91c1c", high)):
        if info:
            xy = ax.projection.transform_point(info["lon"], info["lat"], ccrs.PlateCarree())
            ax.annotate(mark, xy=xy, ha="center", va="center", color=color, fontsize=15, weight="bold",
                        path_effects=halo)
            ax.annotate(f"{info['dam']:.0f}", xy=xy, xytext=(0, -12), textcoords="offset points", ha="center",
                        va="top", color=color, fontsize=7.5, weight="bold", path_effects=halo)
    day = step // 24
    wd = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"][valid.weekday()]
    fig.text(.05, .958, "ECMWF SUB-SEASONAL (S2S)  ·  10 hPa", fontsize=10, weight="bold", color="#19588c")
    fig.text(.05, .928, f"Temperaturanomalie und Geopotenzial · Tag {day}", fontsize=17, weight="bold",
             color="#111827")
    fig.text(.05, .902, f"Gültig {wd} {valid:%d.%m.%Y} 00 UTC  ·  Lauf {cycle:%d.%m.%Y} 00 UTC  ·  +{step} h",
             fontsize=9.5, color="#374151")
    facts = []
    if u60 is not None:
        facts.append(f"U60N-Mittel {u60:.1f} m/s".replace(".", ","))
    if cap is not None:
        facts.append(f"Polkappe 60–90° N {cap:+.1f} K".replace(".", ","))
    if facts:
        fig.text(.05, .879, "  ·  ".join(facts), fontsize=9.5, weight="bold", color="#111827")
    fig.text(.05, .857, "Mittel aus 101 Mitgliedern · Anomalie gegen ERA5 1991–2020 · Linien: Geopotenzial (dam)",
             fontsize=8.5, color="#4b5563")
    cax = fig.add_axes([.12, .095, .76, .018])
    cbar = fig.colorbar(shade, cax=cax, orientation="horizontal", ticks=np.arange(-24, 25, 6))
    cbar.ax.tick_params(labelsize=8.5)
    fig.text(.12, .122, "kälter als normal [K]", fontsize=8.5, color="#1d4ed8")
    fig.text(.88, .122, "wärmer als normal [K]", fontsize=8.5, color="#b91c1c", ha="right")
    fig.text(.05, .045, "Daten: ECMWF S2S (CC BY 4.0) · Referenz: ERA5, Copernicus C3S · Climate Dashboard Deutschland",
             fontsize=7.5, color="#6b7280")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white", dpi=110)
    plt.close(fig)
    buf.seek(0)
    img = Image.open(buf).convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT,
                                                  dither=Image.Dither.NONE)
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, format="PNG")


# ----------------------------------------------------------------- Veröffentlichung

def read_index(root: Path):
    path = root / "maps" / "index.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data.get("runs"), list) else {"runs": []}
    except (OSError, ValueError):
        return {"runs": []}


def candidate_cycles(now):
    """Neueste freigegebene Läufe (S2S nach ≥ 48 h), jüngster zuerst."""
    newest = (now - timedelta(hours=48)).replace(hour=0, minute=0, second=0, microsecond=0)
    return [newest - timedelta(days=i) for i in range(3)]


def publish_run(root: Path, cycle, t_mean, z_mean, coef_t, u60=None, render_maps=True):
    folder = root / "maps" / f"{cycle:%Y%m%d}"
    if folder.exists():
        shutil.rmtree(folder)
    days = []
    for i, step in enumerate(STEPS):
        valid = (cycle + timedelta(hours=step)).date()
        anomaly = t_mean[i] - climate_fields(coef_t, valid)
        height = z_mean[i] / 10.0
        image = f"{PRODUCT}_d{step // 24:02d}.png"
        low, high = extremum(z_mean[i], "min"), extremum(z_mean[i], "max")
        cap = cap_mean(anomaly)
        if render_maps:
            render(folder / image, anomaly, height, cycle=cycle, step=step, valid=valid,
                   u60=u60[i] if u60 else None, cap=cap, low=low, high=high)
        days.append({"day": step // 24, "step_h": step, "valid": valid.isoformat(), "image": image,
                     "polar_cap_anomaly_k": round(cap, 2),
                     "anomaly_min_k": round(float(anomaly.min()), 1), "anomaly_max_k": round(float(anomaly.max()), 1),
                     "vortex_low": low, "high": high, "u60_mean_ms": u60[i] if u60 else None})
    run = {"schema": 1, "provider": PROVIDER, "cycle_utc": cycle.strftime("%Y-%m-%dT00:00:00Z"),
           "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "members": MEMBERS, "level_hpa": 10, "grid_deg": RES, "product": PRODUCT,
           "reference": "ERA5 1991–2020, 00 UTC, 4 Harmonische", "source_url": SOURCE_URL, "license": "CC BY 4.0",
           "days": days}
    (folder / "run.json").parent.mkdir(parents=True, exist_ok=True)
    (folder / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    index = read_index(root)
    runs = [r for r in index["runs"] if r.get("cycle_utc") != run["cycle_utc"]]
    runs.append({"cycle_utc": run["cycle_utc"], "path": f"{cycle:%Y%m%d}/", "days": len(days)})
    runs.sort(key=lambda r: r["cycle_utc"], reverse=True)
    keep, drop = runs[:KEEP_RUNS], runs[KEEP_RUNS:]
    for r in drop:
        shutil.rmtree(root / "maps" / r["path"].strip("/"), ignore_errors=True)
    index = {"schema": 1, "provider": PROVIDER, "product": PRODUCT, "level_hpa": 10,
             "generated_utc": run["generated_utc"], "runs": keep}
    (root / "maps" / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    return run


def build_forecast(root: Path, u60_dir=None, now=None, client=None, dates=None):
    now = now or datetime.now(timezone.utc)
    coef_t, _ = load_climatology(root / "climatology")
    published = {r.get("cycle_utc") for r in read_index(root)["runs"]}
    cycles = dates or candidate_cycles(now)
    for cycle in cycles:
        stamp = cycle.strftime("%Y-%m-%dT00:00:00Z")
        if stamp in published:
            print(f"Lauf {cycle:%Y-%m-%d} bereits veröffentlicht", flush=True)
            return None
        try:
            t_mean, z_mean = retrieve_run(cycle, client)
        except Exception as exc:  # noqa: BLE001 – nächstälteren Lauf versuchen, alten Stand behalten
            print(f"Lauf {cycle:%Y-%m-%d} nicht verfügbar: {type(exc).__name__}: {exc}", flush=True)
            continue
        run = publish_run(root, cycle, t_mean, z_mean, coef_t, u60_means(u60_dir, cycle))
        print(f"Karten veröffentlicht: Lauf {cycle:%Y-%m-%d}, {len(run['days'])} Tage", flush=True)
        return run
    raise SystemExit("Kein S2S-Lauf abrufbar; bisherige Karten bleiben erhalten")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", type=Path, required=True, help="Arbeitskopie des Daten-Branches")
    ap.add_argument("--climatology", action="store_true")
    ap.add_argument("--forecast", action="store_true")
    ap.add_argument("--budget-minutes", type=float, default=200)
    ap.add_argument("--u60-dir", type=Path)
    ap.add_argument("--date", help="Lauf JJJJ-MM-TT (mindestens 48 h alt)")
    args = ap.parse_args(argv)
    if args.climatology:
        build_climatology(args.root / "climatology", args.budget_minutes)
    if args.forecast:
        if not (args.root / "climatology" / CLIM_FILE).is_file():
            print("ERA5-Klimatologie noch unvollständig – keine Karten in diesem Lauf", flush=True)
            return 0
        dates = None
        if args.date:
            cycle = datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) - cycle < timedelta(hours=48):
                ap.error("S2S wird erst nach 48 Stunden freigegeben")
            dates = [cycle]
        build_forecast(args.root, args.u60_dir, dates=dates)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
