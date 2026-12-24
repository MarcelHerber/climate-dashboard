#!/usr/bin/env python3
"""Radiosonden-Klimatologie für die deutschen Aufstiegsstationen (Stil SPC Sounding Climatology).

Quelle: NOAA NCEI, Integrated Global Radiosonde Archive (IGRA 2.2), abgeleitete
Parameter je Aufstieg (derived-por). Für jede Station, jeden Kennwert und die
Termine 00 und 12 UTC entstehen:

  * Tagesklimatologie über den ganzen Messzeitraum: Perzentile 10/25/50/75/90 und
    Mittel aus einem gleitenden Fenster von ±7 Kalendertagen, dazu Minimum und
    Maximum genau dieses Kalendertags mit Jahr (Tagesrekorde),
  * Monatsrekorde und die zehn höchsten und tiefsten Werte überhaupt,
  * die Werte der letzten 400 Tage für die aktuelle Kurve.

Vorher werden unplausible Werte entfernt: feste physikalische Grenzen und, je
Kalenderfenster, Werte weiter als 6 robuste Standardabweichungen vom Median
(CAPE/CIN: mehr als das Dreifache des 99. Perzentils, mindestens 500 J/kg).

Ausgabe:
  radiosonden/index.json            Stationen, Kennwerte, Datenstand
  radiosonden/klima_<WMO>.json      Klimatologie je Station
  radiosonden/aktuell.json          letzte 400 Tage aller Stationen
  radiosonden/profile.json          die jüngsten Aufstiege als Profil für das Diagramm

Aktuelle Werte: Weil IGRA einige Tage hinterherhinkt, liest das Skript zusätzlich
die TEMP-Meldungen des DWD (wenige MB) und berechnet daraus dieselben Kennwerte
(radiosonden/aktuell_dwd.json, vorläufig, bis IGRA den Termin enthält).

Datenmenge: IGRA stellt je Station nur eine ZIP-Datei mit dem ganzen Messzeitraum
bereit (zusammen gut 1 GB). Das Skript liest deshalb zuerst das Verzeichnis
(wenige kB) und lädt eine Station nur, wenn IGRA ihre Datei seit dem letzten Lauf
erneuert hat. Bei unveränderten IGRA-Dateien werden nur die aktuellen DWD-Meldungen geladen.

Aufruf:
  python scripts/build_radiosonde_climatology.py            # nur geänderte Stationen
  python scripts/build_radiosonde_climatology.py --alle     # alle Stationen neu
  python scripts/build_radiosonde_climatology.py --cache-dir /tmp/igra   # ZIPs dort ablegen/wiederverwenden
"""
from __future__ import annotations

import argparse
import io
import json
import math
import sys
import time
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "radiosonden"
BASE = "https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/derived-por/"
USER_AGENT = "climate-dashboard-radiosonden/1.0 (+GitHub Actions)"
WINDOW = 7            # ±Tage für Perzentile und Mittel
MIN_N = 20            # Mindestzahl Werte im Fenster
RECENT_DAYS = 400
MISSING = {-99999, -88888, -9999, -8888}

STATIONS = [
    # IGRA-ID, WMO, Name, Breite, Länge, Höhe m
    ("GMM00010035", "10035", "Schleswig", 54.5275, 9.5487, 43),
    ("GMM00010113", "10113", "Norderney", 53.7123, 7.1519, 12),
    ("GMM00010184", "10184", "Greifswald", 54.0967, 13.4056, 2),
    ("GMM00010238", "10238", "Bergen", 52.8152, 9.9248, 70),
    ("GMM00010304", "10304", "Meppen", 52.7155, 7.3176, 19),
    ("GMM00010393", "10393", "Lindenberg", 52.2085, 14.1180, 98),
    ("GMM00010410", "10410", "Essen", 51.4041, 6.9677, 150),
    ("GMM00010548", "10548", "Meiningen", 50.5611, 10.3771, 450),
    ("GMM00010618", "10618", "Idar-Oberstein", 49.6927, 7.3263, 376),
    ("GMM00010739", "10739", "Stuttgart", 48.8281, 9.2000, 314),
    ("GMM00010771", "10771", "Kümmersbruck", 49.4283, 11.9016, 416),
    ("GMM00010868", "10868", "München-Oberschleißheim", 48.2446, 11.5525, 484),
    ("GMM00010954", "10954", "Altenstadt", 47.8342, 10.8667, 739),
    # Hohenpeißenberg (10962) steigt kaum zu 00/12 UTC auf und fehlt deshalb.
]

PARAMS = {
    "pw":    {"label": "Ausfällbares Wasser", "unit": "mm", "dec": 1, "info": "Wasserdampf vom Boden bis 500 hPa, als Niederschlagshöhe"},
    "frz":   {"label": "Gefrierniveau", "unit": "m über Grund", "dec": 0, "info": "Höhe der 0-°C-Grenze über der Station"},
    "t850":  {"label": "Temperatur 850 hPa", "unit": "°C", "dec": 1, "info": "etwa 1,5 km Höhe"},
    "t700":  {"label": "Temperatur 700 hPa", "unit": "°C", "dec": 1, "info": "etwa 3 km Höhe"},
    "t500":  {"label": "Temperatur 500 hPa", "unit": "°C", "dec": 1, "info": "etwa 5,5 km Höhe"},
    "h500":  {"label": "Geopotential 500 hPa", "unit": "gpdam", "dec": 1, "info": "Höhe der 500-hPa-Fläche"},
    "shear": {"label": "Windscherung 0–6 km", "unit": "m/s", "dec": 1, "info": "Betrag der Windänderung zwischen Boden und 6 km über Grund"},
    "li":    {"label": "Lifted Index", "unit": "K", "dec": 0, "info": "negativ = labil"},
    "ki":    {"label": "K-Index", "unit": "", "dec": 0, "info": "Gewitterneigung aus 850/700/500 hPa"},
    "tti":   {"label": "Total Totals", "unit": "", "dec": 0, "info": "Gewitterneigung aus 850 und 500 hPa"},
    "cape":  {"label": "CAPE", "unit": "J/kg", "dec": 0, "info": "laut IGRA; ohne freies Konvektionsniveau 0"},
    "cin":   {"label": "CIN", "unit": "J/kg", "dec": 0, "info": "laut IGRA; ohne freies Konvektionsniveau 0"},
}
HEADER = ["PW", "INVPRESS", "INVHGT", "INVTEMPDIF", "MIXPRESS", "MIXHGT", "FRZPRESS", "FRZHGT",
          "LCLPRESS", "LCLHGT", "LFCPRESS", "LFCHGT", "LNBPRESS", "LNBHGT", "LI", "SI", "KI", "TTI", "CAPE", "CIN"]


def iv(s: str):
    s = s.strip()
    if not s:
        return None
    v = int(s)
    return None if v in MISSING else v


# --------------------------------------------------------------- Download
def fetch(url: str, retries: int = 4, timeout: int = 300, pause: int = 10) -> bytes:
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as exc:  # Netzwerk, 5xx
            last = exc
            if attempt + 1 < retries:
                time.sleep(pause * (attempt + 1))
    raise RuntimeError(f"{url}: {last}")


def fetch_listing() -> dict:
    """{Dateiname: Änderungszeit} aus dem IGRA-Verzeichnis (eine kleine Anfrage)."""
    import re
    html = fetch(BASE).decode("utf-8", "replace")
    return dict(re.findall(r'href="([A-Z0-9]+-drvd\.txt\.zip)">[^<]*</a></td>\s*<td[^>]*>([^<]+)</td>', html))


def open_station(sid: str, cache: Path | None):
    name = f"{sid}-drvd.txt.zip"
    if cache:
        p = cache / name
        if not p.exists():
            p.write_bytes(fetch(BASE + name))
        zf = zipfile.ZipFile(p)
    else:
        zf = zipfile.ZipFile(io.BytesIO(fetch(BASE + name)))
    return io.TextIOWrapper(zf.open(zf.namelist()[0]), encoding="ascii", errors="replace")


# --------------------------------------------------------------- Aufstiege auswerten
def nominal(y, m, d, h):
    """Termin 00 oder 12 UTC; 22–23 UTC zählt als 00 UTC des Folgetags."""
    day = date(y, m, d)
    if h in (22, 23):
        return day + timedelta(days=1), 0, 24 - h
    if h in (0, 1, 2):
        return day, 0, h
    if 10 <= h <= 14:
        return day, 12, abs(h - 12)
    return None


def evaluate(hdr: dict, levels: list[list[int]]) -> dict:
    out = {}
    if hdr["PW"] is not None:
        out["pw"] = hdr["PW"] / 100
    if hdr["FRZHGT"] is not None:
        out["frz"] = float(hdr["FRZHGT"])
    for key, name in (("li", "LI"), ("ki", "KI"), ("tti", "TTI")):
        if hdr[name] is not None:
            out[key] = float(hdr[name])
    no_lfc = hdr["LFCPRESS"] is None
    if hdr["CAPE"] is not None:
        out["cape"] = float(hdr["CAPE"])
    elif no_lfc and hdr["LI"] is not None:
        out["cape"] = 0.0
    if hdr["CIN"] is not None:
        out["cin"] = float(hdr["CIN"])
    elif no_lfc and hdr["LI"] is not None:
        out["cin"] = 0.0

    winds, z_sfc = [], None
    for lv in levels:
        if len(lv) < 18:
            continue
        p, rep_z, calc_z, temp = lv[0], lv[1], lv[2], lv[3]
        u, v = lv[14], lv[16]
        z = calc_z if calc_z not in MISSING else (rep_z if rep_z not in MISSING else None)
        if z_sfc is None and z is not None:
            z_sfc = z
        if p in (85000, 70000, 50000) and temp not in MISSING:
            out[f"t{p // 100}"] = round(temp / 10 - 273.15, 1)
        if p == 50000 and z is not None:
            out["h500"] = z / 10
        if z is not None and u not in MISSING and v not in MISSING:
            winds.append((z, u / 10, v / 10))
    if winds and z_sfc is not None:
        winds.sort()
        z0, u0, v0 = winds[0]
        if z0 - z_sfc <= 300:
            target = z_sfc + 6000
            below = [w for w in winds if w[0] <= target]
            above = [w for w in winds if w[0] >= target]
            if below and above and above[0][0] - below[-1][0] <= 2500:
                (za, ua, va), (zb, ub, vb) = below[-1], above[0]
                f = 0 if zb == za else (target - za) / (zb - za)
                u6, v6 = ua + f * (ub - ua), va + f * (vb - va)
                out["shear"] = round(math.hypot(u6 - u0, v6 - v0), 1)
    return out


def read_station(sid: str, cache: Path | None):
    """({(datum, termin): werte}, letzte Aufstiege) – pro Termin der Aufstieg mit kleinster
    Zeitabweichung und meisten Schichten; dazu die Rohschichten der letzten Termine für das Diagramm."""
    from collections import deque
    best: dict = {}
    tail: deque = deque(maxlen=PROFILE_KEEP * 3)
    fh = open_station(sid, cache)
    hdr = key = None
    levels: list = []

    def flush():
        if key is None:
            return
        score = (key[2], -len(levels))
        old = best.get(key[:2])
        if old is None or score < old[0]:
            best[key[:2]] = (score, evaluate(hdr, levels))
            if levels:
                if tail and tail[-1][0] == key[:2]:
                    tail.pop()
                tail.append((key[:2], levels))

    for line in fh:
        if line.startswith("#"):
            flush()
            y, m, d, h = int(line[13:17]), int(line[18:20]), int(line[21:23]), int(line[24:26])
            hdr = dict(zip(HEADER, (iv(line[37 + 6 * k:43 + 6 * k]) for k in range(20))))
            nk = nominal(y, m, d, h) if h != 99 else None
            key = nk
            levels = []
        elif key is not None:
            try:
                levels.append([int(x) for x in line.split()])
            except ValueError:
                pass
    flush()
    return {k: v[1] for k, v in best.items() if v[1]}, list(tail)


# --------------------------------------------------------------- Plausibilitätsprüfung
# Physikalische Grenzen für Deutschland; was außerhalb liegt, ist ein Mess- oder Kodierfehler.
BOUNDS = {"pw": (0, 70), "frz": (0, 6000), "t850": (-40, 35), "t700": (-45, 25), "t500": (-60, 5),
          "h500": (460, 610), "shear": (0, 80), "li": (-25, 50), "ki": (-80, 60), "tti": (-20, 75),
          "cape": (0, 8000), "cin": (-2000, 2000)}
ROBUST_K = 6.0   # Werte weiter als 6 robuste Standardabweichungen vom Fenster-Median gelten als Fehler
SKEWED = {"cape", "cin"}


def quality_control(obs: dict) -> dict:
    """Entfernt unplausible Werte und gibt die Zahl der entfernten Werte je Kennwert zurück."""
    removed = defaultdict(int)
    for p, (lo, hi) in BOUNDS.items():
        for v in obs.values():
            if p in v and not lo <= v[p] <= hi:
                del v[p]
                removed[p] += 1
    for p in PARAMS:
        for hour in (0, 12):
            by_doy = defaultdict(list)
            for (d, h), v in obs.items():
                if h == hour and p in v:
                    by_doy[doy_index(d)].append(v)
            limits = {}
            for i in range(366):
                win = [abs(v[p]) if p in SKEWED else v[p]
                       for off in range(-WINDOW, WINDOW + 1) for v in by_doy.get((i + off) % 366, [])]
                if len(win) < 50:
                    continue
                a = np.asarray(win, float)
                if p in SKEWED:
                    limits[i] = (None, max(3 * np.percentile(a, 99), 500.0))
                else:
                    q10, q50, q90 = np.percentile(a, [10, 50, 90])
                    sigma = max((q90 - q10) / 2.563, 1e-6)
                    limits[i] = (q50 - ROBUST_K * sigma, q50 + ROBUST_K * sigma)
            for i, rows in by_doy.items():
                if i not in limits:
                    continue
                lo, hi = limits[i]
                for v in rows:
                    x = abs(v[p]) if p in SKEWED else v[p]
                    if (lo is not None and x < lo) or x > hi:
                        del v[p]
                        removed[p] += 1
    return dict(removed)



# --------------------------------------------------------------- Aktuelle DWD-Meldungen
# IGRA ergänzt neue Aufstiege erst nach einigen Tagen. Die jüngsten Aufstiege kommen
# deshalb aus den TEMP-Meldungen (TTAA/TTBB), die der DWD laufend unter
# weather/weather_reports/radiosonde/txt/ veröffentlicht (rund zwei Tage rückwirkend,
# zusammen wenige MB). Aus dem Profil werden dieselben Kennwerte berechnet wie bei IGRA.
# Gegen 392 IGRA-Aufstiege (Lindenberg, Jun–Dez 2026) liegt die mittlere Abweichung bei
# 0,06 mm (PW), 0,1 K (Temperaturen, Indizes), 0,7 K (LI), 44 m (Gefrierniveau),
# 1,0 m/s (Scherung) und 42 J/kg (CAPE, Korrelation 0,98).
DWD_TXT = "https://opendata.dwd.de/weather/weather_reports/radiosonde/txt/"
DWD_FILE = "aktuell_dwd.json"
DWD_KEEP_DAYS = 60
RD, CP, G, LV, EPS = 287.04, 1005.7, 9.80665, 2.501e6, 0.622
STD_LEVELS = {"00": 1000, "92": 925, "85": 850, "70": 700, "50": 500, "40": 400, "30": 300,
              "25": 250, "20": 200, "15": 150, "10": 100}
WIND_TOP = {"1": 100, "2": 200, "3": 300, "4": 400, "5": 500, "6": 600, "7": 700, "8": 850, "9": 925, "0": 1000}


def _es(tc):
    return 6.112 * np.exp(17.67 * tc / (tc + 243.5))


def _mixr(tdc, p):
    e = _es(tdc)
    return EPS * e / (p - e)


def _moist_lapse(tk, p):
    w = _mixr(tk - 273.15, p)
    return ((RD * tk + LV * w) / p) / (CP + (LV * LV * w * EPS) / (RD * tk * tk))


def _parcel(t0c, td0c, p0, plevs):
    """Temperatur (K) und Mischungsverhältnis eines Bodenpaketes auf den Druckflächen plevs (absteigend)."""
    t0, td0 = t0c + 273.15, td0c + 273.15
    w0 = _mixr(td0c, p0)
    tl = 1 / (1 / (td0 - 56) + np.log(t0 / td0) / 800) + 56          # Bolton (1980)
    pl = p0 * (tl / t0) ** (CP / RD)
    out, tm, pm = [], tl, pl
    for p in plevs:
        if p >= pl:
            out.append((t0 * (p / p0) ** (RD / CP), w0))
            continue
        while pm - p > 1e-6:
            dp = min(5.0, pm - p)
            k1 = _moist_lapse(tm, pm)
            k2 = _moist_lapse(tm - k1 * dp, pm - dp)
            tm, pm = tm - 0.5 * (k1 + k2) * dp, pm - dp
        out.append((tm, _mixr(tm - 273.15, p)))
    return out


def _dec_t(g):
    if len(g) != 5 or "/" in g[:3]:
        return None, None
    ttt = int(g[:3])
    t = -ttt / 10 if ttt % 2 else ttt / 10
    if "/" in g[3:]:
        return t, None
    d = int(g[3:])
    dpd = d / 10 if d <= 50 else (d - 50 if d >= 56 else None)
    return t, (None if dpd is None else round(t - dpd, 1))


def _dec_w(g, knots):
    if len(g) != 5 or "/" in g:
        return None, None
    d, f = int(g[:3]), int(g[3:])
    if d % 5:
        f += 100 * (d % 5)
        d -= d % 5
    if d > 360:
        return None, None
    return d, round(f * 0.514444 if knots else float(f), 1)


def _dec_h(pp, hhh):
    if "/" in hhh:
        return None
    h = int(hhh)
    if pp == "00":
        return -(h - 500) if h >= 500 else h
    if pp == "92":
        return h
    if pp == "85":
        return 1000 + h
    if pp == "70":
        return 3000 + h if h < 500 else 2000 + h
    if pp in ("50", "40"):
        return h * 10
    if pp in ("30", "25"):
        return (h + 1000) * 10 if h < 500 else h * 10
    return (h + 1000) * 10


def _tokens(msg):
    import re
    return re.findall(r"[0-9/]{5}", msg)


def _parse_temp(msg, part):
    tk = _tokens(msg)
    if len(tk) < 3 or "/" in tk[0][:4]:
        return None
    day = int(tk[0][:2])
    knots = day > 50
    day = day - 50 if knots else day
    lv, i = [], 2
    if part == "A":
        top = WIND_TOP.get(tk[0][4])
        while i < len(tk):
            g0 = tk[i]
            if g0.startswith("99") and i == 2:
                p = None if "/" in g0[2:] else int(g0[2:]) + (1000 if int(g0[2:]) < 100 else 0)
                t, td = _dec_t(tk[i + 1]) if i + 1 < len(tk) else (None, None)
                wd, ws = _dec_w(tk[i + 2], knots) if i + 2 < len(tk) else (None, None)
                lv.append(dict(p=p, t=t, td=td, wd=wd, ws=ws, z=None, sfc=True))
                i += 3
                continue
            pp = g0[:2]
            if pp not in STD_LEVELS:
                break
            p = STD_LEVELS[pp]
            t, td = _dec_t(tk[i + 1]) if i + 1 < len(tk) else (None, None)
            wd = ws = None
            if top is not None and p >= top and i + 2 < len(tk):
                wd, ws = _dec_w(tk[i + 2], knots)
                i += 3
            else:
                i += 2
            lv.append(dict(p=p, t=t, td=td, wd=wd, ws=ws, z=_dec_h(pp, g0[2:])))
    else:
        wind = False
        while i + 1 < len(tk):
            g0 = tk[i]
            if g0 == "21212":
                wind, i = True, i + 1
                continue
            nn, ppp = g0[:2], g0[2:]
            if not (nn.isdigit() and nn[0] == nn[1]) or "/" in ppp:
                break
            p = int(ppp) + (1000 if int(ppp) < 100 else 0)
            if wind:
                wd, ws = _dec_w(tk[i + 1], knots)
                lv.append(dict(p=p, t=None, td=None, wd=wd, ws=ws, z=None))
            else:
                t, td = _dec_t(tk[i + 1])
                lv.append(dict(p=p, t=t, td=td, wd=None, ws=None, z=None))
            i += 2
    return dict(wmo=tk[1], day=day, hour=int(tk[0][2:4]), lv=lv)


def _profile(levels, elev):
    lv = [l for l in levels if l.get("p")]
    sfc = [l for l in lv if l.get("sfc") and l.get("p")]
    if not sfc:
        return None
    psfc = sfc[0]["p"]
    merged = {}
    for l in sorted((l for l in lv if l["p"] <= psfc + 0.01), key=lambda l: -l["p"]):
        d = merged.setdefault(l["p"], dict(p=l["p"], t=None, td=None, wd=None, ws=None, z=None))
        for k in ("t", "td", "wd", "ws", "z"):
            if d[k] is None and l.get(k) is not None:
                d[k] = l[k]
    lv = sorted(merged.values(), key=lambda l: -l["p"])
    arr = lambda k: np.array([np.nan if l[k] is None else l[k] for l in lv], float)
    p, t, td, zr = arr("p"), arr("t"), arr("td"), arr("z")
    if np.isnan(t[0]) or (~np.isnan(t)).sum() < 3:
        return None
    lp, ok, okd = np.log(p), ~np.isnan(t), ~np.isnan(td)
    t_i = np.interp(-lp, -lp[ok], t[ok])
    td_i = np.full_like(p, np.nan)
    if okd.sum() >= 2:
        td_i = np.where(p >= p[okd].min(), np.interp(-lp, -lp[okd], td[okd]), np.nan)
    tv = (t_i + 273.15) * (1 + 0.61 * np.where(np.isnan(td_i), 0, _mixr(np.nan_to_num(td_i, nan=-80), p)))
    z = np.zeros_like(p)
    z[0] = elev
    for i in range(1, len(p)):
        z[i] = z[i - 1] + RD / G * 0.5 * (tv[i] + tv[i - 1]) * np.log(p[i - 1] / p[i])
    okz = ~np.isnan(zr)
    okz[0] = False
    if okz.any():  # an die gemeldeten Höhen der Hauptdruckflächen anlehnen
        z = z + np.interp(-lp, -np.concatenate([[lp[0]], lp[okz]]), np.concatenate([[0.0], (zr - z)[okz]]))
    return dict(p=p, t=t_i, td=td_i, z=z, zr=zr, t_raw=t, td_raw=td, wd=arr("wd"), ws=arr("ws"), elev=elev)


def _kennwerte(pr) -> dict:
    out = {}
    p, t, td, z, elev = pr["p"], pr["t"], pr["td"], pr["z"], pr["elev"]
    pi = list(np.round(p).astype(int))
    for lev in (850, 700, 500):
        if lev in pi and not np.isnan(pr["t_raw"][pi.index(lev)]):
            out[f"t{lev}"] = round(float(pr["t_raw"][pi.index(lev)]), 1)
    if 500 in pi:
        zz = pr["zr"][pi.index(500)]
        out["h500"] = round(float((zz if not np.isnan(zz) else z[pi.index(500)]) / 10), 1)
    okd = ~np.isnan(td)
    if okd.sum() >= 3 and p[okd].min() <= 500:        # wie IGRA: Boden bis 500 hPa
        pp = p[okd]
        q = _mixr(td[okd], pp)
        m = pp >= 500
        pp, q = pp[m], q[m]
        out["pw"] = round(float(np.sum(0.5 * (q[1:] + q[:-1]) * (pp[:-1] - pp[1:])) * 100 / G), 1)
    if t[0] <= 0:
        out["frz"] = 0.0
    else:
        below = np.where(t <= 0)[0]
        if len(below):
            i = below[0]
            f = t[i - 1] / (t[i - 1] - t[i])
            out["frz"] = float(round(z[i - 1] + f * (z[i] - z[i - 1]) - elev))
    t850, t700, t500 = out.get("t850"), out.get("t700"), out.get("t500")
    td850 = td[pi.index(850)] if 850 in pi else np.nan
    td700 = td[pi.index(700)] if 700 in pi else np.nan
    if None not in (t850, t700, t500) and not np.isnan(td850) and not np.isnan(td700):
        out["ki"] = float(round(t850 - t500 + td850 - (t700 - td700)))
    if None not in (t850, t500) and not np.isnan(td850):
        out["tti"] = float(round(t850 + td850 - 2 * t500))
    if not np.isnan(td[0]) and p[-1] <= 500:
        if t500 is not None:
            out["li"] = float(round(t500 - (_parcel(t[0], td[0], p[0], [500.0])[0][0] - 273.15)))
        grid = np.arange(p[0], max(p[-1], 100.0), -5.0)
        lg = -np.log(grid)
        te = np.interp(lg, -np.log(p), t) + 273.15
        tde = np.where(grid >= p[okd].min(), np.interp(lg, -np.log(p[okd]), td[okd]), np.nan)
        par = _parcel(t[0], td[0], p[0], grid)
        tvp = np.array([a * (1 + 0.61 * w) for a, w in par])
        tve = te * (1 + 0.61 * np.where(np.isnan(tde), 0, _mixr(np.nan_to_num(tde, nan=-80), grid)))
        buoy = RD * (tvp - tve)
        area = 0.5 * (buoy[1:] + buoy[:-1]) * np.log(grid[:-1] / grid[1:])
        pos = np.where(buoy[1:] > 0)[0]
        if len(pos):
            out["cape"] = float(round(np.sum(np.clip(area[pos[0]:], 0, None))))
            out["cin"] = float(round(np.sum(np.clip(area[:pos[0]], None, 0))))
        else:
            out["cape"] = out["cin"] = 0.0
    okw = ~np.isnan(pr["wd"]) & ~np.isnan(pr["ws"])
    if okw.sum() >= 2:
        zw = z[okw] - elev
        u = -pr["ws"][okw] * np.sin(np.radians(pr["wd"][okw]))
        v = -pr["ws"][okw] * np.cos(np.radians(pr["wd"][okw]))
        if zw[0] <= 300 and zw.max() >= 6000:
            out["shear"] = round(float(math.hypot(np.interp(6000, zw, u) - u[0], np.interp(6000, zw, v) - v[0])), 1)
    for k, (lo, hi) in BOUNDS.items():
        if k in out and not lo <= out[k] <= hi:
            del out[k]
    return out


def igra_terms(recent: dict) -> dict:
    """Nur tatsächlich belegte IGRA-Termine ersetzen eine DWD-Meldung."""
    terms = defaultdict(set)
    for wmo, rec in recent["stations"].items():
        start = date.fromisoformat(rec["start"])
        for hours in rec["values"].values():
            for hour, values in hours.items():
                for i, value in enumerate(values):
                    if value is not None:
                        terms[wmo].add((i, hour))
        terms[wmo] = {f"{(start + timedelta(days=i)).isoformat()}T{hour}" for i, hour in terms[wmo]}
    return terms


def temp_date(fdate: date, day: int):
    # Meldungen um Mitternacht können im vorherigen Monat abgelegt sein.
    for offset in range(-2, 2):
        candidate = fdate + timedelta(days=offset)
        if candidate.day == day:
            return candidate
    return None


def update_dwd(covered: dict) -> None:
    """Liest die TEMP-Meldungen des DWD und ergänzt radiosonden/aktuell_dwd.json."""
    import re
    path = OUT / DWD_FILE
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"stations": {}}
    before = json.dumps(state["stations"], sort_keys=True)
    html = fetch(DWD_TXT, retries=3, timeout=30, pause=3).decode("utf-8", "replace")
    files = sorted(set(re.findall(r'href="(gda01-temp-(\d{12})\.txt)"', html)))
    if not files:
        raise RuntimeError("Keine TEMP-Dateien im DWD-Verzeichnis gefunden")
    msgs = defaultdict(lambda: {"A": [], "B": []})
    elev = {s[1]: s[5] for s in STATIONS}
    from concurrent.futures import ThreadPoolExecutor

    def get(item):
        try:
            return item, fetch(DWD_TXT + item[0], retries=3, timeout=30, pause=3)
        except Exception as exc:
            print(f"::warning::DWD: {item[0]} nicht geladen ({exc})")
            return item, None

    with ThreadPoolExecutor(max_workers=6) as pool:
        loaded = list(pool.map(get, files))
    for (name, stamp), raw in loaded:
        if raw is None:
            continue
        text = raw.decode("latin-1").replace("\r", " ").replace("\n", " ")
        fdate = date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:8]))
        for part, tag in (("A", "TTAA"), ("B", "TTBB")):
            for m in re.findall(tag + r"\s+([0-9/]{5}\s+10\d{3}[^=]*)=", text):
                r = _parse_temp(m, part)
                if not r or r["wmo"] not in elev or r["hour"] not in (0, 6, 12, 18):
                    continue
                d = temp_date(fdate, r["day"])
                if d is None:
                    continue
                msgs[(r["wmo"], d, r["hour"])][part].append(r["lv"])
    added = 0
    profiles = defaultdict(dict)
    for (wmo, d, hour), parts in msgs.items():
        if not parts["A"]:
            continue
        lv = max(parts["A"], key=len) + (max(parts["B"], key=len) if parts["B"] else [])
        try:
            pr = _profile(lv, elev[wmo])
            vals = _kennwerte(pr) if pr else {}
        except (ValueError, ArithmeticError, IndexError) as exc:
            print(f"::warning::Unvollständiger TEMP-Aufstieg {wmo} {d} {hour:02d} UTC: {exc}")
            continue
        if not vals:
            continue
        key = f"{d.isoformat()}T{hour:02d}"
        if hour in (0, 12):
            added += 1
        if key in covered.get(wmo, ()):
            continue
        profiles[wmo][key] = {"lev": temp_profile(pr), "vals": vals}
        if hour in (0, 12):
            state["stations"].setdefault(wmo, {})[key] = vals
    if merge_profiles(profiles, "DWD"):
        print("DWD: Profile für das Diagramm aktualisiert")
    if not added:
        print("::warning::Keine 00/12-UTC-Profile aus TEMP ausgewertet")
    # aufräumen: alt oder inzwischen von IGRA abgedeckt
    cutoff = (datetime.now(timezone.utc).date() - timedelta(days=DWD_KEEP_DAYS)).isoformat()
    for wmo, rows in state["stations"].items():
        terms = covered.get(wmo, set())
        for key in [k for k in rows if k[:10] < cutoff or k in terms]:
            del rows[key]
    state["stations"] = {w: dict(sorted(r.items())) for w, r in state["stations"].items() if r}
    if path.exists() and json.dumps(state["stations"], sort_keys=True) == before:
        print(f"DWD: {len(files)} Dateien, keine neuen Aufstiege")
        return
    state.update(generated_at=datetime.now(timezone.utc).isoformat(timespec="minutes"),
                 source="DWD Open Data, TEMP-Meldungen (TTAA/TTBB); Kennwerte selbst berechnet, vorläufig")
    path.write_text(json.dumps(state, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"DWD: {len(files)} Dateien, {added} Aufstiege ausgewertet, "
          f"{sum(len(r) for r in state['stations'].values())} gespeichert")


# --------------------------------------------------------------- Profile für das Diagramm
PROFILE_FILE = "profile.json"
PROFILE_KEEP = 6


def _r(x, nd=1):
    return None if x is None or not math.isfinite(x) else round(float(x), nd)


def igra_profile(levels: list[list[int]]) -> dict | None:
    """Schichten aus der IGRA-Derived-Datei in Druck, Höhe, Temperatur, Taupunkt und Wind umrechnen."""
    rows = []
    for lv in levels:
        if len(lv) < 18 or lv[0] <= 0 or lv[0] in MISSING:
            continue
        p = lv[0] / 100
        z = lv[2] if lv[2] not in MISSING else (lv[1] if lv[1] not in MISSING else None)
        t = None if lv[3] in MISSING else lv[3] / 10 - 273.15
        td = None
        if lv[9] not in MISSING and lv[9] > 0:
            e = lv[9] / 1000                               # hPa
            a = math.log(e / 6.112)
            td = 243.5 * a / (17.67 - a)
        wd = ws = None
        if lv[14] not in MISSING and lv[16] not in MISSING:
            u, v = lv[14] / 10, lv[16] / 10
            ws = math.hypot(u, v)
            wd = (math.degrees(math.atan2(-u, -v)) + 360) % 360 if ws > 0 else 0.0
        rows.append((p, z, t, td, wd, ws))
    rows.sort(key=lambda r: -r[0])
    if sum(100 <= r[0] <= 1050 and r[2] is not None for r in rows) < 5:
        return None
    return {"p": [_r(r[0]) for r in rows], "z": [None if r[1] is None else int(r[1]) for r in rows],
            "t": [_r(r[2]) for r in rows], "td": [_r(r[3]) for r in rows],
            "wd": [None if r[4] is None else int(round(r[4])) for r in rows], "ws": [_r(r[5]) for r in rows]}


def temp_profile(pr: dict) -> dict:
    nn = lambda a, nd=1: [_r(x, nd) for x in a]
    return {"p": nn(pr["p"]), "z": [None if math.isnan(x) else int(round(x)) for x in pr["z"]],
            "t": nn(pr["t_raw"]), "td": nn(pr["td_raw"]),
            "wd": [None if math.isnan(x) else int(x) for x in pr["wd"]], "ws": nn(pr["ws"])}


def merge_profiles(new: dict, source: str) -> bool:
    """new = {wmo: {"2026-12-22T12": {"lev": ..., "vals": ...}}}; behält je Station die jüngsten Aufstiege.
    Für denselben Termin hat IGRA (qualitätsgeprüft) Vorrang vor der DWD-Meldung."""
    path = OUT / PROFILE_FILE
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"stations": {}}
    before = json.dumps(state["stations"], sort_keys=True)
    for wmo, rows in new.items():
        cur = {r["time"]: r for r in state["stations"].get(wmo, [])}
        for t, row in rows.items():
            old = cur.get(t)
            if old and old["source"] == "IGRA" and source == "DWD":
                continue
            cur[t] = {"time": t, "source": source, **row}
        state["stations"][wmo] = sorted(cur.values(), key=lambda r: r["time"], reverse=True)[:PROFILE_KEEP]
    if json.dumps(state["stations"], sort_keys=True) == before:
        return False
    state["generated_at"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
    path.write_text(json.dumps(state, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return True


# --------------------------------------------------------------- Klimatologie
def doy_index(d: date) -> int:
    """Index 0..365 eines Kalendertags in einem Schaltjahr (29.2. = 59)."""
    return (date(2000, d.month, d.day) - date(2000, 1, 1)).days


def climatology(series: list[tuple[date, float]], dec: int) -> dict:
    by_doy = defaultdict(list)
    for d, v in series:
        by_doy[doy_index(d)].append((v, d.year))
    r = lambda x: None if x is None else round(float(x), dec) if dec else int(round(float(x)))
    keys = ["n", "p10", "p25", "p50", "mean", "p75", "p90", "min", "minY", "max", "maxY"]
    out = {k: [] for k in keys}
    for i in range(366):
        win = []
        for off in range(-WINDOW, WINDOW + 1):
            win.extend(v for v, _ in by_doy.get((i + off) % 366, []))
        exact = by_doy.get(i, [])
        if len(win) >= MIN_N:
            a = np.asarray(win)
            q = np.percentile(a, [10, 25, 50, 75, 90])
            vals = [len(exact), *q[:3], a.mean(), *q[3:]]
        else:
            vals = [len(exact)] + [None] * 6
        out["n"].append(vals[0])
        for k, v in zip(["p10", "p25", "p50", "mean", "p75", "p90"], vals[1:]):
            out[k].append(r(v))
        if exact:
            lo = min(exact, key=lambda t: t[0])
            hi = max(exact, key=lambda t: t[0])
            out["min"].append(r(lo[0])); out["minY"].append(lo[1])
            out["max"].append(r(hi[0])); out["maxY"].append(hi[1])
        else:
            for k in ("min", "minY", "max", "maxY"):
                out[k].append(None)
    return out


def records(series: list[tuple[date, int, float]], dec: int) -> dict:
    r = lambda x: round(x, dec) if dec else int(round(x))
    s = sorted(series, key=lambda t: t[2])
    top = lambda lst: [[d.isoformat(), h, r(v)] for d, h, v in lst]
    months = {}
    for mth in range(1, 13):
        sub = [t for t in series if t[0].month == mth]
        if sub:
            lo, hi = min(sub, key=lambda t: t[2]), max(sub, key=lambda t: t[2])
            months[mth] = [top([lo])[0], top([hi])[0]]
    return {"max": top(s[::-1][:10]), "min": top(s[:10]), "months": months}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--alle", "--klima", dest="alle", action="store_true",
                    help="alle Stationen neu laden und rechnen, auch ohne neue IGRA-Daten")
    ap.add_argument("--cache-dir", help="Ordner für die IGRA-ZIPs (wiederverwenden statt neu laden)")
    ap.add_argument("--stationen", help="nur diese WMO-Nummern, kommagetrennt")
    ap.add_argument("--ohne-dwd", action="store_true", help="keine aktuellen DWD-Meldungen einlesen")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    cache = Path(args.cache_dir) if args.cache_dir else None
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
    wanted = set(args.stationen.split(",")) if args.stationen else None

    now = datetime.now(timezone.utc)
    recent_from = now.date() - timedelta(days=RECENT_DAYS)
    index = {"generated_at": now.isoformat(timespec="minutes"), "params": PARAMS, "window_days": WINDOW,
             "source": "NOAA NCEI, Integrated Global Radiosonde Archive (IGRA 2.2), abgeleitete Parameter",
             "stations": []}
    prev = {}
    if (OUT / "index.json").exists():
        prev = {s["wmo"]: s for s in json.loads((OUT / "index.json").read_text(encoding="utf-8"))["stations"]}
    try:
        listing = fetch_listing()
        if not listing:
            raise ValueError("Keine IGRA-Dateien in der Liste erkannt")
    except Exception as exc:
        print(f"::warning::IGRA-Verzeichnis nicht lesbar ({exc}). Bestehende Daten bleiben erhalten.")
        listing = {}
    aktuell_path = OUT / "aktuell.json"
    aktuell = json.loads(aktuell_path.read_text(encoding="utf-8")) if aktuell_path.exists() else {"stations": {}}
    aktuell["generated_at"] = index["generated_at"]
    processed = 0

    for sid, wmo, name, lat, lon, elev in STATIONS:
        old = prev.get(wmo)
        if wanted and wmo not in wanted:
            if old:
                index["stations"].append(old)
            continue
        modified = listing.get(f"{sid}-drvd.txt.zip")
        if (not args.alle and old and (not modified or old.get("igra_modified") == modified)
                and (OUT / f"klima_{wmo}.json").exists() and wmo in aktuell["stations"]):
            index["stations"].append(old)
            print(f"{wmo} {name}: IGRA-Datei unverändert ({modified}), nichts geladen")
            continue
        t0 = time.time()
        try:
            obs, tail = read_station(sid, cache)
        except Exception as exc:
            print(f"::warning::{wmo} {name}: fehlgeschlagen: {exc}")
            if old:
                index["stations"].append(old)
            continue
        removed = quality_control(obs)
        obs = {k: v for k, v in obs.items() if v}
        if len(obs) < 3650:
            print(f"::warning::{wmo} {name}: nur {len(obs)} Aufstiege zu 00/12 UTC, übersprungen")
            if old:
                index["stations"].append(old)
            continue
        keys = sorted(obs)
        last = keys[-1]
        first = keys[0]
        st_meta = {"wmo": wmo, "igra": sid, "name": name, "lat": lat, "lon": lon, "elev": elev,
                   "first": first[0].isoformat(), "last": [last[0].isoformat(), last[1]],
                   "soundings": len(keys), "qc_removed": removed, "igra_modified": modified}
        clim_path = OUT / f"klima_{wmo}.json"
        # Neue Daten geladen: Klimatologie gleich mit erneuern (kein weiterer Download).
        clim = {"wmo": wmo, "name": name, "generated_at": index["generated_at"], "params": {}}
        for p, meta in PARAMS.items():
            clim["params"][p] = {}
            for hour in (0, 12):
                ser = [(d, v[p]) for (d, h), v in obs.items() if h == hour and p in v]
                if len(ser) < 365:
                    continue
                years = sorted({d.year for d, _ in ser})
                clim["params"][p][f"{hour:02d}"] = {
                    "years": [years[0], years[-1]], "count": len(ser),
                    **climatology(ser, meta["dec"]),
                    "records": records([(d, hour, v) for d, v in ser], meta["dec"]),
                }
        clim_path.write_text(json.dumps(clim, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        st_meta["klima_stand"] = index["generated_at"]

        rec = {"start": recent_from.isoformat(), "values": {}}
        days = (now.date() - recent_from).days + 1
        for p, meta in PARAMS.items():
            rec["values"][p] = {}
            for hour in (0, 12):
                arr = [None] * days
                for (d, h), v in obs.items():
                    if h == hour and recent_from <= d <= now.date() and p in v:
                        x = v[p]
                        arr[(d - recent_from).days] = round(x, meta["dec"]) if meta["dec"] else int(round(x))
                rec["values"][p][f"{hour:02d}"] = arr
        aktuell["stations"][wmo] = rec
        index["stations"].append(st_meta)
        processed += 1
        igra_prof = {}
        for (d, h), levels in reversed(tail):
            lev = igra_profile(levels)
            if lev and (d, h) in obs:
                vals = {k: (round(v, PARAMS[k]["dec"]) if PARAMS[k]["dec"] else int(round(v)))
                        for k, v in obs[(d, h)].items()}
                igra_prof[f"{d.isoformat()}T{h:02d}"] = {"lev": lev, "vals": vals}
                if len(igra_prof) >= PROFILE_KEEP:
                    break
        if igra_prof:
            merge_profiles({wmo: igra_prof}, "IGRA")
        else:
            print(f"::warning::{wmo} {name}: kein darstellbares IGRA-Profil")
        print(f"{wmo} {name}: {len(keys)} Termine {first[0]}–{last[0]} {last[1]:02d} UTC, {time.time() - t0:.0f} s")

    if processed == 0:
        print("Keine neuen IGRA-Daten, IGRA-Dateien bleiben unverändert.")
    else:
        (OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        aktuell_path.write_text(json.dumps(aktuell, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if not args.ohne_dwd:
        try:
            update_dwd(igra_terms(aktuell))
        except Exception as exc:
            print(f"::warning::DWD-Meldungen nicht verarbeitet: {exc}")
    return 0 if index["stations"] else 1


if __name__ == "__main__":
    sys.exit(main())
