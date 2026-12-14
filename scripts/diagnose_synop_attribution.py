#!/usr/bin/env python3
"""Diagnose der Tageszuordnung vorläufiger SYNOP-Tagesextreme (nur lesend).

Die produktive Berechnung (synop_anomalies.daily.compute_daily) bleibt unverändert. Dieses Skript öffnet den
SYNOP-Speicher nur lesend, schreibt ausschließlich in ein eigenes Archiv und veröffentlicht nichts auf der Karte.

schnappschuss: sichert die Rohmeldungen (Terminwert, gemeldetes Maximum und Minimum) je UTC-Tag dauerhaft. Der
    produktive Speicher hält Meldungen nur 7 Tage; erst die Sicherung macht 30 und mehr Tage auswertbar.
auswertung: vergleicht mit nationalen GHCN-Daily-Werten desselben Ortstags, des Vortags und des Folgetags.
    Ausgeschlossen sind Werte mit QC-Kennzeichen und GSOD (Quelle "S"). SSOD (Quelle "2", Nachfolger von GSOD) ist
    ebenfalls aus SYNOP abgeleitet und daher keine unabhängige Referenz: Es erscheint nur getrennt als
    Plausibilitätsprüfung und zählt nie für die Abnahme. Die GHCN-Werte werden bei jedem Lauf für die letzten 180 Tage
    neu geladen, damit verspätete Veröffentlichungen (in Europa oft erst nach Wochen) nachrücken; ältere Ergebnisse
    bleiben eingefroren im Archiv. Stationen ohne unabhängige Referenz werden für die jüngsten 30 Tage gegen ihre
    eigenen Terminwerte und gegen SSOD geprüft.

Getrennt ausgewertet werden Tmax und Tmin; Kontinent (aus dem WMO-Block, Europa als Kontrollregion) und WMO-Block;
gemeldete und aus Terminwerten abgeleitete Extreme; je einzelner Extremwertmeldung die Meldestunde (UTC und Ortszeit),
der Abstand zur vorigen Meldung derselben Gruppe und der geschätzte Extremwertzeitraum. Der Zeitraum steht nicht in
der Meldung; geschätzt wird er aus den Terminwerten: Ein Maximum über P Stunden muss mindestens so hoch sein wie jeder
Terminwert dieser P Stunden (Minimum entsprechend). "Vereinbar mit P" widerlegt P nicht, beweist es aber auch nicht.

Verfahren je Stationstag (die Simulationen sind Kandidaten für die spätere Korrektur, nicht produktiv):
- produktion:  compute_daily unverändert wie im Betrieb (Meldung zählt zum Ortsdatum ihres Meldezeitpunkts).
- abgeleitet:  compute_daily nur mit Terminwerten (ohne gemeldete Extreme), für alle Tage mit genügend Terminen.
- sim_typisch: gemeldeter Extremwert zum Ortsdatum des letzten typischen Eintrittszeitpunkts (Tmax 15 Uhr, Tmin 5 Uhr
               Ortszeit) innerhalb des geschätzten Zeitraums; liegt keiner darin, zum Ortsdatum der Zeitraummitte.
- sim_morgen:  Höchstwerte aus Meldungen vor 12 Uhr Ortszeit zählen zum Vortag; Tiefstwerte unverändert.
- sim_zeitraum: Zeitraum je Station, Meldestunde und Element aus den Terminwerten des Archivs gelernt (längster
               Zeitraum, mit dem die Gruppe in mindestens 95 % der Fälle vereinbar ist; ohne Referenzdaten). Gruppen,
               deren Zeitraum höchstens 3 Stunden über den Ortstag hinausragt, zählen zu diesem Tag; übergreifende
               Gruppen nur, wenn der Tag keine solche Gruppe hat, und dann zum Tag ihres typischen Eintrittszeitpunkts.
               Gruppen ohne bestimmbaren Zeitraum bleiben unberücksichtigt.
Die Simulationen rechnen mit derselben Funktion compute_daily; nur der Zuordnungstag der gemeldeten Extreme ändert sich.

Abnahmekriterien je Gruppe (für die spätere Korrektur): mindestens 90 % innerhalb ±0,5 °C, mittlere Abweichung
höchstens ±0,2 °C, mindestens 100 Stationstage; keine wesentliche Verschlechterung (mehr als 2 Prozentpunkte oder
0,1 °C) in Gruppen, die die Kriterien bisher erfüllen.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vendor" / "synop-anomalies" / "src"))
from synop_anomalies.daily import compute_daily  # noqa: E402

GHCN_ACCESS = "https://www.ncei.noaa.gov/data/global-historical-climatology-network-daily/access/{gid}.csv"
TIME_FMT = "%Y-%m-%dT%H:%MZ"
TOL = 0.5 + 1e-6                 # Übereinstimmung (Werte auf 0,1 °C)
PERIOD_TOL = 0.3                 # Rundung und Sensorunterschied bei der Zeitraumschätzung
ACCEPT_SHARE, ACCEPT_BIAS, MIN_N = 0.90, 0.2, 100
DEGRADE_PP, DEGRADE_BIAS = 2.0, 0.1
GHCN_WINDOW_DAYS = 180           # so lange werden verspätete GHCN-Werte nachgeladen
EVAL_LAG_DAYS = 2                # jüngere Ortstage sind in Amerika und Ozeanien noch nicht vollständig
TAIL_STEPS = (48_000, 160_000, 480_000)
RECENT_DAYS = 30                 # Stationen ohne unabhängige Referenz: eigene Terminwerte und SSOD, jüngste 30 Tage
NEAR_DERIVED, SIGNATURE_MARGIN = 1.0, 1.0
PROD = dict(min_obs=6, min_span_hours=15.0, allow_derived=True, complete_only=False)   # Parameter wie im Betrieb
ELEMENTS = ("tmax", "tmin")
SYNOP_DERIVED_SOURCES = {"S", "2"}   # GSOD und SSOD: aus denselben SYNOP-Meldungen abgeleitet, nicht unabhängig
TYPICAL_HOUR = {"tmax": 15, "tmin": 5}
METHODS = ("produktion", "abgeleitet", "sim_typisch", "sim_morgen", "sim_zeitraum")
SIMULATIONS = ("sim_typisch", "sim_morgen", "sim_zeitraum")
SSOD_SOURCE = "2"
PROFILE_WINDOWS = (24, 18, 12, 6, 3, 1)
PROFILE_RATE, PROFILE_MIN_N, PROFILE_SPILL_H = 0.95, 5, 3.0
PERIOD_LABELS = {24: "vereinbar mit 24 h", 12: "vereinbar mit 12 h, nicht 24 h", 6: "vereinbar mit 6 h, nicht 12 h",
                 0: "unvereinbar schon mit 6 h", -1: "nicht bestimmbar"}
EUROPEAN_RUSSIA = {22, 26, 27, 33, 34}
REPORT_COLS = ["station", "obs_time", "temp", "tmax", "tmin"]
PAIR_FIELDS = ["date", "wmo", "ghcnd_id", "element", "method", "source", "value", "g_prev", "g_day", "g_next", "g_quelle"]
INTERNAL_FIELDS = ["date", "wmo", "element", "method", "source", "value", "d_prev", "d_day", "d_next"]
REPORT_FIELDS = ["date", "wmo", "obs_time", "element", "utc_hour", "local_hour", "period", "gap_h", "value",
                 "g_prev", "g_day", "g_next", "g_quelle", "profil_h"]


def continent(wmo: str) -> str:
    """Grobe Zuordnung über den WMO-Block; Europa einschließlich europäischem Russland, Belarus und Ukraine,
    Grönland zu Nordamerika."""
    b = int(str(wmo)[:2])
    if 4200 <= int(wmo) <= 4499:                                         # Grönland (Block 04 ohne Island)
        return "Nord- und Mittelamerika"
    if b <= 19 or b in EUROPEAN_RUSSIA:
        return "Europa"
    if b <= 59:
        return "Asien"
    if b <= 69:
        return "Afrika"
    if b <= 79:
        return "Nord- und Mittelamerika"
    if b <= 88:
        return "Südamerika"
    if b == 89:
        return "Antarktis"
    return "Ozeanien, Südwestpazifik"


def utc_offset_h(lon: Optional[float]) -> float:
    """Wie compute_daily: mittlere Ortszeit aus dem Längengrad, auf Viertelstunden gerundet."""
    return round((lon or 0.0) / 15.0 * 4) / 4


# ------------------------------------------------------------------------------------------- Dateien
def fmt(x) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return ""
    if isinstance(x, (float, np.floating)):
        return f"{x:.1f}"
    return str(x)


def write_csv_gz(path: Path, fields: Sequence[str], rows: Iterable[Sequence]) -> bool:
    """Gleichbleibende Bytes für gleichen Inhalt (kein Zeitstempel im gzip-Kopf); schreibt nur bei Änderung."""
    text = io.StringIO()
    w = csv.writer(text, lineterminator="\n")
    w.writerow(fields)
    w.writerows(rows)
    raw = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
        gz.write(text.getvalue().encode("utf-8"))
    data = raw.getvalue()
    if path.is_file() and path.read_bytes() == data:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)
    return True


def read_csv_gz(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False)


# ------------------------------------------------------------------------------------------- Archiv der Rohmeldungen
def snapshot(db: Path, archive: Path) -> Dict[str, Tuple[int, bool]]:
    """Rohmeldungen je UTC-Tag sichern; Vereinigung mit bereits Gesichertem, neuere Werte ersetzen ältere."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)            # nur lesend
    try:
        rows = con.execute("SELECT station, obs_time, temp, tmax, tmin FROM reports "
                           "WHERE temp IS NOT NULL OR tmax IS NOT NULL OR tmin IS NOT NULL").fetchall()
    finally:
        con.close()
    by_day: Dict[str, Dict[Tuple[str, str], tuple]] = {}
    for station, obs, temp, tmax, tmin in rows:
        by_day.setdefault(obs[:10], {})[(station, obs)] = tuple(fmt(None if v is None else float(v)) for v in (temp, tmax, tmin))
    result = {}
    for day, new in sorted(by_day.items()):
        path = archive / "reports" / f"{day}.csv.gz"
        merged: Dict[Tuple[str, str], tuple] = {}
        if path.is_file():
            for r in read_csv_gz(path).itertuples(index=False):
                merged[(r.station, r.obs_time)] = (r.temp, r.tmax, r.tmin)
        merged.update(new)
        changed = write_csv_gz(path, REPORT_COLS, ([s, t, *v] for (s, t), v in sorted(merged.items())))
        result[day] = (len(merged), changed)
    return result


def load_reports(archive: Path, first: date, last: date, stations: Optional[set] = None) -> pd.DataFrame:
    frames = []
    d = first
    while d <= last:
        path = archive / "reports" / f"{d.isoformat()}.csv.gz"
        if path.is_file():
            df = pd.read_csv(path, dtype={"station": str})
            frames.append(df[df["station"].isin(stations)] if stations is not None else df)
        d += timedelta(days=1)
    if not frames:
        return pd.DataFrame({"station": pd.Series(dtype=str), "obs_time": pd.Series(dtype="datetime64[ns, UTC]"),
                             "temp": pd.Series(dtype=float), "tmax": pd.Series(dtype=float), "tmin": pd.Series(dtype=float)})
    df = pd.concat(frames, ignore_index=True)
    df["obs_time"] = pd.to_datetime(df["obs_time"], format=TIME_FMT, utc=True)
    for col in ("temp", "tmax", "tmin"):
        df[col] = pd.to_numeric(df[col], errors="coerce").astype(float)
    df = df.drop_duplicates(["station", "obs_time"], keep="last")
    return df.sort_values(["station", "obs_time"]).reset_index(drop=True)


# ------------------------------------------------------------------------------------------- nationale GHCN-Werte
def parse_access_lines(header_line: str, lines: List[str], first: date) -> Tuple[Dict[str, Dict[str, tuple]], Optional[str]]:
    """({'tmax': {Datum: (°C, Quelle)}, 'tmin': ...}, frühestes Datum im Ausschnitt); ohne QC-Kennzeichen und ohne
    GSOD. SSOD (Quelle "2") bleibt mit Kennung erhalten und wird nur getrennt als Plausibilitätsprüfung verwendet."""
    head = next(csv.reader([header_line]))
    idx = {k: i for i, k in enumerate(head)}
    out: Dict[str, Dict[str, tuple]] = {"tmax": {}, "tmin": {}}
    if "DATE" not in idx:
        return out, None
    earliest = None
    for f in csv.reader(lines):
        if len(f) <= idx["DATE"] or len(f[idx["DATE"]]) != 10:
            continue
        day = f[idx["DATE"]]
        earliest = day if earliest is None or day < earliest else earliest
        if day < first.isoformat():
            continue
        for el in ("TMAX", "TMIN"):
            i, a = idx.get(el), idx.get(el + "_ATTRIBUTES")
            if i is None or len(f) <= i or not f[i].strip():
                continue
            attrs = (f[a] if a is not None and len(f) > a else "").split(",")
            qflag = attrs[1].strip() if len(attrs) > 1 else ""
            sflag = attrs[2].strip() if len(attrs) > 2 else ""
            if qflag or sflag == "S":                                    # GSOD bleibt draußen
                continue
            try:
                out[el.lower()][day] = (int(f[i]) / 10, sflag or "-")
            except ValueError:
                continue
    return out, earliest


class Ghcn:
    """Lädt je Station Kopfzeile und Dateiende der GHCN-access-Datei (HTTP-Range); vergrößert das Ende bei Bedarf."""

    def __init__(self, workers: int = 16):
        self.workers = workers

    @staticmethod
    def _get(url: str, rng: str, size: int) -> Optional[bytes]:
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers={"Range": rng, "User-Agent": "climate-dashboard-synop-diagnose/1"})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    data = resp.read()
                    if resp.status == 200 and rng.startswith("bytes=-") and len(data) > size:
                        data = data[-size:]                              # Server ohne Range-Unterstützung
                    return data
            except urllib.error.HTTPError as exc:
                if exc.code in (404, 410, 416):
                    return None
            except (urllib.error.URLError, TimeoutError, OSError):
                pass
            time.sleep(2 * (attempt + 1))
        return None

    def station(self, gid: str, first: date):
        url = GHCN_ACCESS.format(gid=gid)
        head = self._get(url, "bytes=0-16383", 16384)
        if not head:
            return None
        header_line = head.decode("utf-8", "replace").split("\n", 1)[0].strip()
        values = None
        for size in TAIL_STEPS:
            data = self._get(url, f"bytes=-{size}", size)
            if data is None:
                return None
            lines = data.decode("utf-8", "replace").splitlines()
            whole = len(data) < size
            values, earliest = parse_access_lines(header_line, lines if whole else lines[1:], first)
            if whole or (earliest is not None and earliest <= first.isoformat()):
                break
        return values

    def fetch(self, gids: Iterable[str], first: date) -> Dict[str, Dict[str, Dict[str, float]]]:
        gids = sorted(set(gids))
        with ThreadPoolExecutor(self.workers) as pool:
            return {g: v for g, v in zip(gids, pool.map(lambda g: self.station(g, first), gids)) if v}


def ghcn_frame(values: Dict[str, Dict[str, Dict[str, float]]]) -> pd.DataFrame:
    rows = [(gid, el, date.fromisoformat(d), v, src) for gid, els in values.items() for el, days in els.items()
            for d, (v, src) in days.items()]
    return pd.DataFrame(rows, columns=["ghcnd_id", "element", "date", "g", "g_quelle"])


def attach_ghcn(df: pd.DataFrame, ghcn: pd.DataFrame) -> pd.DataFrame:
    """Hängt nationale GHCN-Werte des Vortags, Tags und Folgetags an (Spalten ghcnd_id, element, date nötig)."""
    out = df
    for col, shift in (("g_prev", -1), ("g_day", 0), ("g_next", 1)):
        g = ghcn.assign(date=ghcn["date"] - timedelta(days=shift)).rename(columns={"g": col})
        g = g if col == "g_day" else g.drop(columns="g_quelle")
        out = out.merge(g, on=["ghcnd_id", "element", "date"], how="left")
    return out


# ------------------------------------------------------------------------------------------- Zeitraum je Meldung
def classify_period(values, kind: str, ext: Dict[int, np.ndarray], cnt: Dict[int, np.ndarray]) -> np.ndarray:
    """Größter geprüfter Zeitraum (24/12/6 h), mit dem der Extremwert vereinbar ist. 12 bzw. 6 nur, wenn der
    nächstlängere Zeitraum geprüft und widerlegt ist; -1: nicht bestimmbar; 0: schon mit 6 h unvereinbar."""
    v = np.atleast_1d(np.asarray(values, dtype=float))
    need = {6: 2, 12: 3, 24: 3}
    checked, good = {}, {}
    for h in (6, 12, 24):
        e = np.atleast_1d(np.asarray(ext[h], dtype=float))
        c = np.atleast_1d(np.asarray(cnt[h], dtype=float))
        checked[h] = (np.nan_to_num(c) >= need[h]) & ~np.isnan(e)
        with np.errstate(invalid="ignore"):
            ok = v >= e - PERIOD_TOL if kind == "tmax" else v <= e + PERIOD_TOL
        good[h] = checked[h] & ok
    return np.select([good[24], good[12] & checked[24], good[12], good[6] & checked[12], good[6],
                      checked[6] | checked[12] | checked[24]], [24, 12, -1, 6, -1, 0], default=-1)


def report_details(reports: pd.DataFrame) -> pd.DataFrame:
    """Je Extremwertmeldung: Zeitraumklasse und Abstand zur vorigen Meldung derselben Gruppe (Stunden)."""
    df = reports.sort_values(["station", "obs_time"]).reset_index(drop=True)
    rolled = {}
    by_station = df.set_index("obs_time").groupby("station", sort=True)["temp"]
    for h in (6, 12, 24):
        r = by_station.rolling(f"{h}h")
        rolled[h] = (r.max().to_numpy(), r.min().to_numpy(), r.count().to_numpy())
    frames = []
    for col in ELEMENTS:
        mask = df[col].notna().to_numpy()
        if not mask.any():
            continue
        ext = {h: rolled[h][0 if col == "tmax" else 1][mask] for h in rolled}
        cnt = {h: rolled[h][2][mask] for h in rolled}
        sub = df.loc[mask, ["station", "obs_time", col]].rename(columns={col: "value"})
        sub["element"] = col
        sub["period"] = classify_period(sub["value"].to_numpy(), col, ext, cnt)
        gap = sub.groupby("station")["obs_time"].diff().dt.total_seconds() / 3600.0
        sub["gap_h"] = gap.round().astype("Int64")
        frames.append(sub)
    if not frames:
        return pd.DataFrame(columns=["station", "obs_time", "value", "element", "period", "gap_h"])
    return pd.concat(frames, ignore_index=True)


# ------------------------------------------------------------------------------------------- Tageswerte je Verfahren
def simulate(reports: pd.DataFrame, longitudes: Dict[str, float], tmax_day: pd.Series, tmin_day: pd.Series) -> pd.DataFrame:
    """compute_daily mit vorgegebenem Zuordnungstag der gemeldeten Extreme: Die Terminwerte bleiben an ihrem
    Meldezeitpunkt, die gemeldeten Extreme werden als zusätzliche Zeilen ohne Terminwert auf 12 Uhr Ortszeit des
    Zuordnungstags gelegt. Terminzahl, Zeitspanne und Qualitätsprüfung rechnet compute_daily unverändert."""
    offset = reports["station"].map(lambda s: utc_offset_h(longitudes.get(s, 0.0)))
    base = reports.assign(tmax=np.nan, tmin=np.nan)
    extra = []
    for col, day in (("tmax", tmax_day), ("tmin", tmin_day)):
        m = reports[col].notna()
        noon = pd.to_datetime(pd.Series(day[m], index=reports.index[m]).astype(str)).dt.tz_localize("UTC") + pd.Timedelta(hours=12)
        virt = pd.DataFrame({"station": reports.loc[m, "station"],
                             "obs_time": noon - pd.to_timedelta(offset[m], unit="h"),
                             "temp": np.nan, "tmax": np.nan, "tmin": np.nan})
        virt[col] = reports.loc[m, col]
        extra.append(virt)
    allrows = pd.concat([base[REPORT_COLS], *extra], ignore_index=True)
    return compute_daily(allrows, longitudes, **PROD)


def assigned_days(reports: pd.DataFrame, longitudes: Dict[str, float], details: pd.DataFrame) -> Dict[str, Dict[str, pd.Series]]:
    local = reports["obs_time"] + pd.to_timedelta(reports["station"].map(lambda s: utc_offset_h(longitudes.get(s, 0.0))), unit="h")
    out = {"sim_typisch": {}, "sim_morgen": {}}
    for col in ELEMENTS:
        per = details[details["element"] == col][["station", "obs_time", "period"]]
        p = reports[["station", "obs_time"]].merge(per, on=["station", "obs_time"], how="left")["period"].to_numpy()
        hours = np.where(np.isin(p, (6, 12, 24)), p, 12).astype(float)
        typical = TYPICAL_HOUR[col]
        cand_day = (local - pd.Timedelta(hours=typical)).dt.floor("D")           # letzter typischer Zeitpunkt ≤ Meldung
        cand = cand_day + pd.Timedelta(hours=typical)
        inside = (local - cand) < pd.to_timedelta(hours, unit="h")
        mid = (local - pd.to_timedelta(hours / 2, unit="h")).dt.floor("D")
        out["sim_typisch"][col] = pd.Series(np.where(inside, cand_day.dt.date, mid.dt.date), index=reports.index)
    morning = local.dt.hour < 12
    out["sim_morgen"]["tmax"] = pd.Series(np.where(morning, (local - pd.Timedelta(days=1)).dt.date, local.dt.date), index=reports.index)
    out["sim_morgen"]["tmin"] = pd.Series(local.dt.date.to_numpy(), index=reports.index)
    return out


def period_profile(reports: pd.DataFrame) -> Dict[Tuple[str, str, int], Optional[int]]:
    """Zeitraum je (Element, Station, UTC-Stunde): längstes Fenster aus PROFILE_WINDOWS, mit dem die gemeldeten Extreme
    in mindestens 95 % der Fälle vereinbar sind (mindestens 5 prüfbare Meldungen). Nur aus den Terminwerten, ohne
    Referenzdaten. None: kein Fenster passt, etwa weil der Zeitraum vor dem Meldetermin endet."""
    df = reports.sort_values(["station", "obs_time"]).reset_index(drop=True)
    by_station = df.set_index("obs_time").groupby("station", sort=True)["temp"]
    hour = df["obs_time"].dt.hour.to_numpy()
    rolled = {}
    for w in PROFILE_WINDOWS:
        r = by_station.rolling(f"{w}h")
        rolled[w] = (r.max().to_numpy(), r.min().to_numpy(), r.count().to_numpy())
    profile: Dict[Tuple[str, str, int], Optional[int]] = {}
    for col in ELEMENTS:
        v = df[col].to_numpy(dtype=float)
        has = ~np.isnan(v)
        if not has.any():
            continue
        rates = {}
        for w in PROFILE_WINDOWS:
            ext, cnt = rolled[w][0 if col == "tmax" else 1], rolled[w][2]
            ok = has & (cnt >= (1 if w <= 3 else 2 if w == 6 else 3)) & ~np.isnan(ext)
            with np.errstate(invalid="ignore"):
                cons = v >= ext - PERIOD_TOL if col == "tmax" else v <= ext + PERIOD_TOL
            t = pd.DataFrame({"station": df["station"].to_numpy()[ok], "hour": hour[ok], "c": cons[ok]})
            rates[w] = t.groupby(["station", "hour"])["c"].agg(["mean", "size"])
        keys = df.loc[has, ["station"]].assign(hour=hour[has]).drop_duplicates().itertuples(index=False, name=None)
        for station, h in keys:
            chosen = None
            for w in PROFILE_WINDOWS:
                tab = rates[w]
                if (station, h) in tab.index:
                    m, n = tab.loc[(station, h)]
                    if n >= PROFILE_MIN_N and m >= PROFILE_RATE:
                        chosen = w
                        break
            profile[(col, station, int(h))] = chosen
    return profile


def profile_days(reports: pd.DataFrame, longitudes: Dict[str, float], profile) -> Tuple[pd.DataFrame, Dict[str, pd.Series]]:
    """Zuordnung für sim_zeitraum: Liefert Meldungen (nicht verwendete Gruppen geleert) und den Tag je Gruppe."""
    local = reports["obs_time"] + pd.to_timedelta(reports["station"].map(lambda s: utc_offset_h(longitudes.get(s, 0.0))), unit="h")
    hour = reports["obs_time"].dt.hour
    out = reports.copy()
    days: Dict[str, pd.Series] = {}
    for col in ELEMENTS:
        period = pd.Series([profile.get((col, s, int(h))) for s, h in zip(reports["station"], hour)],
                           index=reports.index, dtype=float)
        use = reports[col].notna() & period.notna()
        start = local - pd.to_timedelta(period.fillna(0), unit="h")
        end_day = (local - pd.Timedelta(microseconds=1)).dt.floor("D")          # Meldung um 00:00 gehört zum Vortag
        before = (end_day - start).dt.total_seconds() / 3600                     # Anteil vor dem Endtag
        within_end = (local - end_day).dt.total_seconds() / 3600                 # Anteil im Endtag
        inside_end, inside_prev = before <= PROFILE_SPILL_H, within_end <= PROFILE_SPILL_H
        typical = TYPICAL_HOUR[col]
        cand_day = (local - pd.Timedelta(hours=typical)).dt.floor("D")
        in_window = (cand_day + pd.Timedelta(hours=typical)) > start
        mid_day = (local - pd.to_timedelta(period.fillna(0) / 2, unit="h")).dt.floor("D")
        day = np.where(inside_end, end_day, np.where(inside_prev, end_day - pd.Timedelta(days=1),
                                                     np.where(in_window, cand_day, mid_day)))
        day = pd.Series(pd.DatetimeIndex(day).date, index=reports.index)
        inside = inside_end | inside_prev
        have_inside = set(zip(reports.loc[use & inside, "station"], day[use & inside]))
        crossing = use & ~inside
        drop = crossing & pd.Series([(s, dd) in have_inside for s, dd in zip(reports["station"], day)], index=reports.index)
        out.loc[~use | drop, col] = np.nan
        days[col] = day
    return out, days


def daily_methods(reports: pd.DataFrame, longitudes: Dict[str, float], details: pd.DataFrame,
                  profile=None) -> Dict[str, pd.DataFrame]:
    out = {"produktion": compute_daily(reports[REPORT_COLS], longitudes, **PROD),
           "abgeleitet": compute_daily(reports.assign(tmax=np.nan, tmin=np.nan)[REPORT_COLS], longitudes, **PROD)}
    days = assigned_days(reports, longitudes, details)
    for name in ("sim_typisch", "sim_morgen"):
        out[name] = simulate(reports, longitudes, days[name]["tmax"], days[name]["tmin"])
    profile = period_profile(reports) if profile is None else profile
    reduced, pdays = profile_days(reports, longitudes, profile)
    out["sim_zeitraum"] = simulate(reduced, longitudes, pdays["tmax"], pdays["tmin"])
    return out


def long_pairs(methods: Dict[str, pd.DataFrame], gid_of: Dict[str, str]) -> pd.DataFrame:
    frames = []
    for name, frame in methods.items():
        for el in ELEMENTS:
            f = frame[["station", "date", el, el + "_source"]].rename(columns={el: "value", el + "_source": "source", "station": "wmo"})
            f = f[f["value"].notna()]
            frames.append(f.assign(element=el, method=name))
    df = pd.concat(frames, ignore_index=True)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df["ghcnd_id"] = df["wmo"].map(gid_of)
    df["source"] = df["source"].fillna("")
    return df


# ------------------------------------------------------------------------------------------- Archiv der Ergebnisse
def merge_archive(folder: Path, df: pd.DataFrame, fields: List[str], key: List[str]) -> int:
    """Je Ortstag zusammenführen; neue Werte ersetzen alte, was in diesem Lauf fehlt, bleibt erhalten."""
    changed = 0
    if df.empty:
        return changed
    df = df.copy()
    for col in fields:
        df[col] = df[col].map(fmt) if col in df else ""
    for day, new in df.groupby("date", sort=True):
        path = folder / f"{day}.csv.gz"
        old = read_csv_gz(path) if path.is_file() else pd.DataFrame(columns=fields)
        merged = pd.concat([old.reindex(columns=fields), new[fields]], ignore_index=True)
        merged = merged.drop_duplicates(key, keep="last").sort_values(key)
        changed += write_csv_gz(path, fields, merged.itertuples(index=False, name=None))
    return changed


def read_archive(folder: Path) -> pd.DataFrame:
    frames = [read_csv_gz(p) for p in sorted(folder.glob("*.csv.gz"))]
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    for col in ("value", "g_prev", "g_day", "g_next", "d_prev", "d_day", "d_next"):
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


# ------------------------------------------------------------------------------------------- Statistik
def add_match(df: pd.DataFrame) -> pd.DataFrame:
    v = df["value"]
    df["match"] = np.select([(v - df["g_day"]).abs() <= TOL, (v - df["g_prev"]).abs() <= TOL, (v - df["g_next"]).abs() <= TOL],
                            ["Tag", "Vortag", "Folgetag"], default="keiner")
    return df


def stats(g: pd.DataFrame) -> dict:
    g = g[g["g_day"].notna()]
    n = len(g)
    if not n:
        return {"n": 0}
    diff = g["value"] - g["g_day"]
    within, mean = float((diff.abs() <= TOL).mean()), float(diff.mean())
    status = ("zu wenige Daten" if n < MIN_N else
              "erfüllt" if within >= ACCEPT_SHARE and abs(mean) <= ACCEPT_BIAS else "nicht erfüllt")
    share = g["match"].value_counts(normalize=True)
    return {"n": n, "within": round(within, 3), "mean": round(mean, 2), "median": round(float(diff.median()), 2),
            "vortag": round(float(share.get("Vortag", 0.0)), 3), "folgetag": round(float(share.get("Folgetag", 0.0)), 3),
            "keiner": round(float(share.get("keiner", 0.0)), 3), "status": status}


def table(df: pd.DataFrame, keys: Sequence[str], min_n: int = 0) -> Dict[str, dict]:
    out = {}
    if df.empty:
        return out
    for k, g in df.groupby(list(keys), sort=True):
        s = stats(g)
        if s["n"] and s["n"] >= min_n:
            out[" | ".join(str(x) for x in (k if isinstance(k, tuple) else (k,)))] = s
    return out


def internal_stats(g: pd.DataFrame) -> dict:
    """Ohne Referenz: Abstand zum aus Terminwerten abgeleiteten Extrem des eigenen Tags und Signaturen der Nachbartage
    (gemeldeter Wert liegt um mehr als 1 °C näher am abgeleiteten Extrem des Vor- bzw. Folgetags)."""
    g = g[g["d_day"].notna()]
    n = len(g)
    if not n:
        return {"n": 0}
    a_day = (g["value"] - g["d_day"]).abs()
    prev = ((g["value"] - g["d_prev"]).abs() + SIGNATURE_MARGIN < a_day).mean()
    nxt = ((g["value"] - g["d_next"]).abs() + SIGNATURE_MARGIN < a_day).mean()
    diff = g["value"] - g["d_day"]
    return {"n": n, "mean": round(float(diff.mean()), 2), "median": round(float(diff.median()), 2),
            "nahe": round(float((a_day <= NEAR_DERIVED).mean()), 3), "vortag": round(float(prev), 3), "folgetag": round(float(nxt), 3)}


def internal_table(df: pd.DataFrame, keys: Sequence[str]) -> Dict[str, dict]:
    out = {}
    if df.empty:
        return out
    for k, g in df.groupby(list(keys), sort=True):
        s = internal_stats(g)
        if s["n"]:
            out[" | ".join(str(x) for x in (k if isinstance(k, tuple) else (k,)))] = s
    return out


def degradation(base: Dict[str, dict], other: Dict[str, dict]) -> List[str]:
    """Gruppen, die die Kriterien bisher erfüllen und durch die Regel wesentlich schlechter würden."""
    flags = []
    for key, b in base.items():
        o = other.get(key)
        if b.get("status") != "erfüllt" or not o or not o.get("n"):
            continue
        if (b["within"] - o["within"]) * 100 > DEGRADE_PP or abs(o["mean"]) - abs(b["mean"]) > DEGRADE_BIAS:
            flags.append(f"{key}: {b['within'] * 100:.1f} % → {o['within'] * 100:.1f} %, "
                         f"mittlere Abweichung {b['mean']:+.2f} → {o['mean']:+.2f} °C")
    return flags


def local_bin(h: int) -> str:
    return "00–05 Uhr" if h < 6 else "06–11 Uhr" if h < 12 else "12–17 Uhr" if h < 18 else "18–23 Uhr"


def gap_label(x: str) -> str:
    return {"": "erste im Archiv", "6": "6 h", "12": "12 h", "24": "24 h", "3": "3 h", "1": "1 h"}.get(x, "andere")


# ------------------------------------------------------------------------------------------- Auswertung gesamt
def internal_rows(methods: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Gemeldete Extreme je Verfahren gegen die aus Terminwerten abgeleiteten Extreme von Vortag, Tag und Folgetag."""
    derived = long_pairs({"abgeleitet": methods["abgeleitet"]}, {})[["wmo", "element", "date", "value"]]
    rows = long_pairs({m: methods[m] for m in ("produktion",) + SIMULATIONS if m in methods}, {})
    rows = rows[rows["source"] == "reported"]
    for col, shift in (("d_prev", -1), ("d_day", 0), ("d_next", 1)):
        d = derived.assign(date=derived["date"] - timedelta(days=shift)).rename(columns={"value": col})
        rows = rows.merge(d, on=["wmo", "element", "date"], how="left")
    return rows


def evaluate(archive: Path, synop_index: dict, today: date, ghcn, log=print) -> dict:
    meta: Dict[str, Tuple[str, Optional[float]]] = {}
    for r in synop_index.get("records", []):
        if r.get("ghcnd_id"):
            meta.setdefault(r["wmo"], (r["ghcnd_id"], r.get("lon")))
    days = sorted(p.name[:10] for p in (archive / "reports").glob("*.csv.gz"))
    if not days:
        return {"fehler": "Das Archiv enthält noch keine Meldungen."}
    last = today - timedelta(days=EVAL_LAG_DAYS)
    first = max(date.fromisoformat(days[0]) + timedelta(days=1), today - timedelta(days=GHCN_WINDOW_DAYS))
    values = ghcn.fetch({gid for gid, _ in meta.values()}, first - timedelta(days=1)) if first <= last else {}
    gid_of = {w: gid for w, (gid, _) in meta.items()}
    ghcn_all = ghcn_frame(values)
    ghcn_ind = ghcn_all[~ghcn_all["g_quelle"].isin(SYNOP_DERIVED_SOURCES)]
    ghcn_ssod = ghcn_all[ghcn_all["g_quelle"] == SSOD_SOURCE]
    ind_ids, ssod_ids = set(ghcn_ind["ghcnd_id"]), set(ghcn_ssod["ghcnd_id"])
    national = {w for w, gid in gid_of.items() if gid in ind_ids}
    log(f"Unabhängige nationale GHCN-Werte für {len(national)} von {len(meta)} Stationen, "
        f"SSOD für {sum(gid in ssod_ids for gid in gid_of.values())}")
    productions = []
    # Durchgang 1: Stationen mit unabhängigem GHCN-Wert über das ganze Nachladefenster.
    # Durchgang 2: alle übrigen Stationen für die jüngsten 30 Tage (eigene Terminwerte und SSOD).
    passes = [(national, first, True), (set(meta) - national, max(first, last - timedelta(days=RECENT_DAYS - 1)), False)]
    for stations, lo, independent in passes:
        if not stations or lo > last:
            continue
        reports = load_reports(archive, lo - timedelta(days=2), last + timedelta(days=2), stations)
        if reports.empty:
            continue
        longitudes = {w: meta[w][1] or 0.0 for w in stations}
        details = report_details(reports)
        profile = period_profile(reports)
        details["profil_h"] = [profile.get((el, st, int(t.hour))) for el, st, t in
                               zip(details["element"], details["station"], details["obs_time"])]
        methods = daily_methods(reports, longitudes, details, profile)
        productions.append(methods["produktion"])
        intern = internal_rows(methods)
        intern = intern[(intern["date"] >= lo) & (intern["date"] <= last)]
        n0 = merge_archive(archive / "intern", intern, INTERNAL_FIELDS, ["wmo", "element", "method"])
        log(f"Archiv intern: {n0} Tagesdateien geändert ({len(stations)} Stationen ab {lo})")
        off = details["station"].map(lambda s: utc_offset_h(longitudes.get(s, 0.0)))
        local = details["obs_time"] + pd.to_timedelta(off, unit="h")
        per_base = details.assign(wmo=details["station"], date=local.dt.date, ghcnd_id=details["station"].map(gid_of),
                                  utc_hour=details["obs_time"].dt.hour, local_hour=local.dt.hour,
                                  obs_time=details["obs_time"].dt.strftime(TIME_FMT))
        pairs_base = long_pairs(methods, gid_of)
        for ref, frame, folder in (("unabhängig", ghcn_ind, ""), ("SSOD", ghcn_ssod, "ssod_")):
            if not independent and folder == "":
                continue
            pairs = attach_ghcn(pairs_base, frame)
            pairs = pairs[(pairs["date"] >= lo) & (pairs["date"] <= last) & pairs["g_day"].notna()]
            per = attach_ghcn(per_base, frame)
            per = per[(per["date"] >= lo) & (per["date"] <= last) & per["g_day"].notna()]
            n1 = merge_archive(archive / f"{folder}pairs", pairs, PAIR_FIELDS, ["wmo", "element", "method"])
            n2 = merge_archive(archive / f"{folder}meldungen", per, REPORT_FIELDS, ["wmo", "obs_time", "element"])
            log(f"Archiv GHCN {ref}: {n1} Tagesdateien Stationstage und {n2} Tagesdateien Einzelmeldungen geändert")
    res = summarize(read_archive(archive / "pairs"), read_archive(archive / "meldungen"), days, today,
                    read_archive(archive / "intern"))
    res["ssod"] = summarize_ssod(read_archive(archive / "ssod_pairs"), read_archive(archive / "ssod_meldungen"))
    res["ghcn_abdeckung"] = coverage_by_continent(meta, values, first)
    if meta and first <= last and not values:
        res["warnung"] = ("GHCN-Daily war in diesem Lauf nicht erreichbar oder lieferte keine Werte; der Vergleich mit "
                          "Referenzwerten beruht nur auf dem Archiv. Der nächste Lauf lädt das ganze Fenster nach.")
    res["replik_abgleich"] = replica_check(pd.concat(productions, ignore_index=True) if productions else pd.DataFrame(),
                                           synop_index, today)
    return res


def summarize_ssod(pairs: pd.DataFrame, per: pd.DataFrame) -> dict:
    """SSOD ist aus denselben SYNOP-Meldungen abgeleitet: nur Plausibilität, nie Abnahme."""
    out: dict = {}
    if pairs.empty:
        return out
    for df in (pairs, per):
        if df.empty:
            continue
        df["continent"] = df["wmo"].map(continent)
        add_match(df)
    order = {m: i for i, m in enumerate(METHODS)}
    tab = table(pairs, ("element", "continent", "method"))
    out["kontinent"] = dict(sorted(tab.items(), key=lambda kv: (kv[0].rsplit(" | ", 1)[0], order.get(kv[0].rsplit(" | ", 1)[1], 9))))
    if not per.empty:
        per["utc"] = per["utc_hour"].astype(int).map(lambda h: f"{h:02d} UTC")
        out["meldungen_utc"] = table(per, ("element", "continent", "utc"), MIN_N)
    return out


def coverage_by_continent(meta, values, first: date) -> Dict[str, dict]:
    out: Dict[str, dict] = {}
    for w, (gid, _) in meta.items():
        c = out.setdefault(continent(w), {"stationen": 0, "mit_nationalen_werten": 0, "mit_ssod": 0, "quellen": {},
                                          "letzte_tage": []})
        c["stationen"] += 1
        v = values.get(gid) or {}
        ind = [day for el in ELEMENTS for day, (_, src) in v.get(el, {}).items() if src not in SYNOP_DERIVED_SOURCES]
        if ind:
            c["mit_nationalen_werten"] += 1
            c["letzte_tage"].append(max(ind))
        if any(src == SSOD_SOURCE for el in ELEMENTS for _, src in v.get(el, {}).values()):
            c["mit_ssod"] += 1
        for src in {src for el in ELEMENTS for _, src in v.get(el, {}).values()}:
            c["quellen"][src] = c["quellen"].get(src, 0) + 1
    for c in out.values():
        days = sorted(c.pop("letzte_tage"))
        c["median_letzter_tag"] = days[len(days) // 2] if days else None
    return dict(sorted(out.items()))


def replica_check(prod: pd.DataFrame, synop_index: dict, today: date) -> dict:
    """Prüft, ob die Nachbildung die veröffentlichten Werte trifft (abgeschlossene Tage bis gestern)."""
    pub = pd.DataFrame([r for r in synop_index.get("records", []) if r.get("element") in ELEMENTS and r.get("value") is not None])
    if pub.empty or prod.empty:
        return {"verglichen": 0}
    pub["date"] = pd.to_datetime(pub["date"]).dt.date
    pub = pub[pub["date"] < today]
    lp = long_pairs({"produktion": prod}, {})
    m = pub.merge(lp, left_on=["wmo", "date", "element"], right_on=["wmo", "date", "element"], suffixes=("_pub", ""))
    if m.empty:
        return {"verglichen": 0}
    same = (m["value_pub"] - m["value"]).abs() <= 0.05
    return {"verglichen": int(len(m)), "gleich": round(float(same.mean()), 4),
            "tage": sorted({d.isoformat() for d in m["date"]})}


def summarize(pairs: pd.DataFrame, per: pd.DataFrame, days: List[str], today: date,
              intern: Optional[pd.DataFrame] = None) -> dict:
    span = pd.date_range(days[0], days[-1], freq="D").strftime("%Y-%m-%d")
    missing = sorted(set(span) - set(days))
    res = {"stand": today.isoformat(),
           "archiv": {"erster_tag": days[0], "letzter_tag": days[-1], "tage": len(days), "fehlende_tage": missing},
           "kriterien": {"anteil_0_5": ACCEPT_SHARE, "mittlere_abweichung": ACCEPT_BIAS, "mindest_stationstage": MIN_N,
                         "verschlechterung_pp": DEGRADE_PP, "verschlechterung_grad": DEGRADE_BIAS}}
    if intern is not None and not intern.empty:
        intern["continent"] = intern["wmo"].map(continent)
        order = {m: i for i, m in enumerate(METHODS)}
        res["intern_kontinent"] = dict(sorted(internal_table(intern, ("element", "continent", "method")).items(),
                                              key=lambda kv: (kv[0].rsplit(" | ", 1)[0], order.get(kv[0].rsplit(" | ", 1)[1], 9))))
    if pairs.empty:
        res["hinweis"] = "Noch keine Stationstage mit unabhängigem nationalem GHCN-Wert."
        return res
    for df in (pairs, per):
        if df.empty:
            continue
        df["continent"] = df["wmo"].map(continent)
        df["block"] = df["wmo"].str[:2]
        add_match(df)
    by = {m: pairs[pairs["method"] == m] for m in METHODS}
    prod = by["produktion"]
    res["umfang"] = {"stationstage": int(len(prod)), "stationen": int(prod["wmo"].nunique()),
                     "ortstage": [prod["date"].min(), prod["date"].max()] if len(prod) else None,
                     "einzelmeldungen": int(len(per))}
    res["produktion_kontinent"] = table(prod, ("element", "continent"))
    res["produktion_quelle"] = table(prod, ("element", "continent", "source"))
    res["produktion_ghcn_quelle"] = table(prod, ("element", "continent", "g_quelle"))
    res["produktion_block"] = table(prod, ("element", "block"), MIN_N)
    res["abgeleitet_kontinent"] = table(by["abgeleitet"], ("element", "continent"))
    if not per.empty:
        per["utc"] = per["utc_hour"].astype(int).map(lambda h: f"{h:02d} UTC")
        per["ortszeit"] = per["local_hour"].astype(int).map(local_bin)
        per["zeitraum"] = per["period"].astype(int).map(PERIOD_LABELS)
        per["abstand"] = per["gap_h"].map(gap_label)
        res["meldungen_utc"] = table(per, ("element", "continent", "utc"))
        res["meldungen_ortszeit"] = table(per, ("element", "continent", "ortszeit"))
        res["meldungen_zeitraum"] = table(per, ("element", "continent", "zeitraum"))
        res["meldungen_abstand"] = table(per, ("element", "continent", "abstand"))
        res["meldungen_block_utc"] = table(per, ("element", "block", "utc"), MIN_N)
        if "profil_h" in per:
            prof = pd.to_numeric(per["profil_h"], errors="coerce")
            per["profil"] = prof.map(lambda h: "nicht bestimmbar" if pd.isna(h) else f"{int(h)} h")
            res["meldungen_profil"] = table(per, ("element", "continent", "utc", "profil"), MIN_N)
    base_c, base_b = res["produktion_kontinent"], table(prod, ("element", "block"))
    res["simulationen"], res["verschlechterung"] = {}, {}
    for m in SIMULATIONS:
        res["simulationen"][m] = table(by[m], ("element", "continent"))
        res["verschlechterung"][m] = degradation(base_c, res["simulationen"][m]) + degradation(base_b, table(by[m], ("element", "block")))
    return res


# ------------------------------------------------------------------------------------------- Bericht
SIM_TITLES = {"produktion": "Produktion", "sim_typisch": "typischer Eintrittszeitpunkt",
              "sim_morgen": "Morgen-Höchstwert zum Vortag", "sim_zeitraum": "gelernter Zeitraum je Meldestunde"}


def markdown(res: dict) -> str:
    if "fehler" in res:
        return f"## Diagnose der SYNOP-Tageszuordnung\n\n{res['fehler']}\n"

    def rows(tab: Dict[str, dict], cols: List[str], unit: str = "Stationstage", judge: bool = True) -> List[str]:
        header = cols + [unit, "±0,5 °C", "mittlere Abw.", "Median", "= Vortag", "= Folgetag", "keiner"] + (["Kriterium"] if judge else [])
        out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
        for k, s in (tab or {}).items():
            out.append(f"| {k} | {s['n']} | {s['within'] * 100:.0f} % | {s['mean']:+.2f} | {s['median']:+.2f} | "
                       f"{s['vortag'] * 100:.0f} % | {s['folgetag'] * 100:.0f} % | {s['keiner'] * 100:.0f} % |"
                       + (f" {s['status']} |" if judge else ""))
        return out if len(out) > 2 else ["Noch keine Daten."]

    a = res["archiv"]
    L = ["## Diagnose der SYNOP-Tageszuordnung (nur lesend)", "",
         f"Stand {res['stand']} · Rohmeldungen im Archiv {a['erster_tag']} bis {a['letzter_tag']} ({a['tage']} UTC-Tage"
         + (f", es fehlen {len(a['fehlende_tage'])}: {', '.join(a['fehlende_tage'][:10])}" if a.get("fehlende_tage") else ", lückenlos")
         + ")."]
    if "umfang" in res:
        u = res["umfang"]
        L += [f"Ausgewertet: {u['stationstage']} Stationstage an {u['stationen']} Stationen "
              f"(Ortstage {u['ortstage'][0]} bis {u['ortstage'][1]}), {u['einzelmeldungen']} einzelne Extremwertmeldungen."]
    L += ["", "Abweichung = SYNOP − nationaler GHCN-Wert desselben Ortstags. „= Vortag“ und „= Folgetag“: Wert weicht vom "
          "eigenen Tag ab, trifft aber den Nachbartag (±0,5 °C). Kriterien: ≥ 90 % innerhalb ±0,5 °C, mittlere "
          "Abweichung ≤ ±0,2 °C, ≥ 100 Stationstage."]
    if res.get("warnung"):
        L += ["", f"> **Warnung:** {res['warnung']}"]
    rep = res.get("replik_abgleich") or {}
    if rep.get("verglichen"):
        L += ["", f"Nachbildung der Produktion: {rep['gleich'] * 100:.1f} % von {rep['verglichen']} veröffentlichten "
              f"Werten ({', '.join(rep['tage'])}) identisch."]
    cov = res.get("ghcn_abdeckung") or {}
    if cov:
        L += ["", "### Referenzdaten je Kontinent (dieser Lauf)", "",
              "| Kontinent | Stationen | mit unabhängigen Werten | Median letzter Tag | mit SSOD | GHCN-Quellen (Stationen) |",
              "|---|---|---|---|---|---|"]
        L += [f"| {k} | {c['stationen']} | {c['mit_nationalen_werten']} | {c['median_letzter_tag'] or '–'} | {c.get('mit_ssod', 0)} | "
              f"{', '.join(f'{q}: {n}' for q, n in sorted(c['quellen'].items(), key=lambda x: -x[1])) or '–'} |" for k, c in cov.items()]
    if "produktion_kontinent" in res:
        overview = {}
        for k, st in res["produktion_kontinent"].items():
            overview[f"{k} | {SIM_TITLES['produktion']}"] = st
            for m in SIMULATIONS:
                if k in res["simulationen"].get(m, {}):
                    overview[f"{k} | {SIM_TITLES[m]}"] = res["simulationen"][m][k]
        L += ["", "### Überblick: Verfahren im Vergleich mit unabhängigen Referenzwerten", "",
              "Nur die Produktion ist auf der Karte; alle anderen Zeilen sind Simulationen."]
        L += [""] + rows(overview, ["Element", "Kontinent", "Verfahren"])
        for m in SIMULATIONS:
            flags = res["verschlechterung"].get(m, [])
            L += ["", f"Verschlechterung bisher zuverlässiger Gruppen durch „{SIM_TITLES[m]}“: "
                  + ("keine." if not flags else f"{len(flags)}")] + [f"- {f}" for f in flags[:25]]
    ssod = res.get("ssod") or {}
    if ssod.get("kontinent"):
        L += ["", "### Plausibilität mit SSOD (nicht unabhängig, keine Abnahme)", "",
              "SSOD (GHCN-Quelle 2) leitet NOAA aus denselben SYNOP-Meldungen ab, mit eigener Tagesabgrenzung. Übereinstimmung "
              "zeigt nur, dass ein Verfahren dieselbe Zuordnung trifft wie NOAA, nicht dass der Wert stimmt. Wo es in "
              "Nordamerika beides gibt, lässt sich SSOD am unabhängigen Vergleich eichen.", ""]
        L += rows({f"{k.rsplit(' | ', 1)[0]} | {SIM_TITLES.get(k.rsplit(' | ', 1)[1], k.rsplit(' | ', 1)[1])}": v
                   for k, v in ssod["kontinent"].items()}, ["Element", "Kontinent", "Verfahren"], judge=False)
        if ssod.get("meldungen_utc"):
            L += ["", "SSOD, Einzelmeldungen nach Meldestunde (ab 100 Meldungen):", ""]
            L += rows(ssod["meldungen_utc"], ["Element", "Kontinent", "Meldestunde"], "Meldungen", judge=False)
    if res.get("intern_kontinent"):
        L += ["", "### Ohne Referenz: gemeldete Extreme gegen die eigenen Terminwerte (alle Kontinente)", "",
              "Abweichung = gemeldetes Extrem − aus den Terminwerten desselben Ortstags abgeleitetes Extrem (beim Maximum "
              "systematisch positiv, weil Termine die Spitze verfehlen). Vortags- bzw. Folgetagssignatur: Der gemeldete Wert "
              "liegt um mehr als 1 °C näher am abgeleiteten Extrem des Nachbartags als am eigenen Tag. Nur gemeldete Extreme; "
              "in Nordamerika mit dem GHCN-Vergleich oben abzugleichen.", "",
              "| Element | Kontinent | Verfahren | Stationstage | mittlere Abw. | Median | ±1 °C | Vortagssignatur | Folgetagssignatur |",
              "|---|---|---|---|---|---|---|---|---|"]
        for k, s in res["intern_kontinent"].items():
            head, method = k.rsplit(" | ", 1)
            L.append(f"| {head} | {SIM_TITLES.get(method, method)} | {s['n']} | {s['mean']:+.2f} | {s['median']:+.2f} | "
                     f"{s['nahe'] * 100:.0f} % | {s['vortag'] * 100:.0f} % | {s['folgetag'] * 100:.0f} % |")
    if res.get("hinweis"):
        return "\n".join(L + ["", res["hinweis"]]) + "\n"
    sections = [
        ("Produktion: gemeldete und abgeleitete Extreme", "produktion_quelle", ["Element", "Kontinent", "Quelle"], "Stationstage", ""),
        ("Produktion nach GHCN-Quelle", "produktion_ghcn_quelle", ["Element", "Kontinent", "GHCN-Quelle"], "Stationstage",
         "Quellkennung des nationalen Werts laut GHCN-Daily (z. B. E = ECA&D, C = Kanada, a = Australien, 1/W = USA)."),
        ("Nur aus Terminwerten abgeleitet", "abgeleitet_kontinent", ["Element", "Kontinent"], "Stationstage",
         "Alle Stationstage mit genügend Terminwerten, ohne gemeldete Extreme."),
        ("Einzelmeldungen nach Meldestunde", "meldungen_utc", ["Element", "Kontinent", "Meldestunde"], "Meldungen",
         "Jede gemeldete Extremwertgruppe einzeln, zugeordnet wie in der Produktion zum Ortsdatum ihres Meldezeitpunkts."),
        ("Einzelmeldungen nach gelerntem Zeitraum (ab 100 Meldungen)", "meldungen_profil",
         ["Element", "Kontinent", "Meldestunde", "Zeitraum"], "Meldungen",
         "Zeitraum je Station und Meldestunde aus den Terminwerten des Archivs (Grundlage von „gelernter Zeitraum“)."),
        ("Einzelmeldungen nach Ortszeit", "meldungen_ortszeit", ["Element", "Kontinent", "Ortszeit"], "Meldungen", ""),
        ("Einzelmeldungen nach geschätztem Extremwertzeitraum", "meldungen_zeitraum", ["Element", "Kontinent", "Zeitraum"], "Meldungen", ""),
        ("Einzelmeldungen nach Abstand zur vorigen Meldung derselben Gruppe", "meldungen_abstand", ["Element", "Kontinent", "Abstand"], "Meldungen", ""),
        ("WMO-Blöcke, Produktion (ab 100 Stationstagen)", "produktion_block", ["Element", "Block"], "Stationstage", ""),
        ("WMO-Blöcke nach Meldestunde (ab 100 Meldungen)", "meldungen_block_utc", ["Element", "Block", "Meldestunde"], "Meldungen", ""),
    ]
    for title, key, cols, unit, note in sections:
        L += ["", f"### {title}", ""] + ([note, ""] if note else []) + rows(res.get(key, {}), cols, unit)
    L += ["", "Hinweis: Nationale Dienste grenzen den Klimatag teils anders ab als der Kalendertag in Ortszeit "
          "(etwa Beobachtungstermin am Morgen). Auch solche Unterschiede erscheinen hier als Abweichung zum Vortag."]
    return "\n".join(L) + "\n"


README = """# Diagnose der SYNOP-Tageszuordnung

Nur lesende Diagnose; die produktive Berechnung bleibt unverändert. Erzeugt von
`scripts/diagnose_synop_attribution.py` (Workflow „SYNOP-Tageszuordnung diagnostizieren“).

- `reports/JJJJ-MM-TT.csv.gz`: gesicherte SYNOP-Rohmeldungen je UTC-Tag (Terminwert, gemeldetes Maximum und Minimum)
- `pairs/JJJJ-MM-TT.csv.gz`: Stationstage je Verfahren mit nationalem GHCN-Wert von Vortag, Tag und Folgetag
- `meldungen/JJJJ-MM-TT.csv.gz`: jede gemeldete Extremwertgruppe mit Meldestunde, Zeitraumklasse und GHCN-Vergleich
- `intern/JJJJ-MM-TT.csv.gz`: gemeldete Extreme gegen die aus Terminwerten abgeleiteten Extreme von Vortag, Tag und Folgetag
- `ssod_pairs/`, `ssod_meldungen/`: dasselbe gegen SSOD (GHCN-Quelle 2); nicht unabhängig, nur Plausibilität
- `summary/latest.md`, `summary/latest.json`, `summary/JJJJ-MM-TT.json`: Auswertung
- `state.json`: letzter Schnappschuss und letzte Auswertung
"""


def update_state(archive: Path, **kw) -> None:
    path = archive / "state.json"
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    state.update(kw)
    archive.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    readme = archive / "README.md"
    if not readme.is_file() or readme.read_text(encoding="utf-8") != README:
        readme.write_text(README, encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Diagnose der SYNOP-Tageszuordnung (nur lesend)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("schnappschuss", help="Rohmeldungen aus dem SYNOP-Speicher sichern")
    s.add_argument("--db", required=True)
    s.add_argument("--archive", required=True)
    e = sub.add_parser("auswertung", help="mit nationalen GHCN-Werten vergleichen")
    e.add_argument("--archive", required=True)
    e.add_argument("--synop", default=str(ROOT / "synop_preliminary" / "index.json"))
    e.add_argument("--today", default="")
    e.add_argument("--workers", type=int, default=16)
    e.add_argument("--markdown-out", default="")
    args = ap.parse_args(argv)
    archive = Path(args.archive)
    if args.cmd == "schnappschuss":
        result = snapshot(Path(args.db), archive)
        update_state(archive, letzter_schnappschuss=datetime.now(timezone.utc).strftime(TIME_FMT),
                     gesicherte_tage=len(list((archive / "reports").glob("*.csv.gz"))))
        print("Gesichert: " + ", ".join(f"{d} ({n} Meldungen{', geändert' if ch else ''})" for d, (n, ch) in result.items()))
        return 0 if result else 1
    today = date.fromisoformat(args.today) if args.today else datetime.now(timezone.utc).date()
    res = evaluate(archive, json.loads(Path(args.synop).read_text(encoding="utf-8")), today, Ghcn(args.workers))
    text = markdown(res)
    out = archive / "summary"
    out.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(res, ensure_ascii=False, indent=1, default=str)
    (out / "latest.json").write_text(payload, encoding="utf-8")
    (out / f"{today.isoformat()}.json").write_text(payload, encoding="utf-8")
    (out / "latest.md").write_text(text, encoding="utf-8")
    update_state(archive, letzte_auswertung=today.isoformat())
    if args.markdown_out:
        with open(args.markdown_out, "a", encoding="utf-8") as fh:
            fh.write(text)
    print(text)
    if res.get("warnung"):
        print(f"::warning::{res['warnung']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
