#!/usr/bin/env python3
"""Stufe C des Europa-Anomalie- und Rekordmonitors: nationale Quellen für Länder, die bisher über GHCN-Daily laufen.

Angebunden: Luxemburg (MeteoLux Findel) und Vereinigtes Königreich (Met Office MIDAS Open + ECA&D-UKMO-Tageswerte).

Regeln (Präzisierung des Quellenprinzips)
-----------------------------------------
* Nationale Wetterdienste haben Vorrang.
* Historie und laufendes Jahr dürfen aus unterschiedlichen Quellen stammen, wenn nachweislich dieselbe Station
  und vergleichbare Messgrößen vorliegen. UK: MIDAS-Historie (09-09 UTC) und ECA&D TX9/TN9 der UKMO. Der Nachweis
  ist ein Überlappungstest je Station im letzten MIDAS-Jahr (Tageswerte müssen ohne Datumsversatz übereinstimmen).
  Stationen ohne bestandenen Test bekommen keine ECA&D-Werte.
* Kein stiller Ersatz fehlender Tageswerte: Fehlt ein Tag in der nationalen Quelle, bleibt er fehlend.
* GHCN-Übergabe: Solange ein Land nicht freigegeben ist (``europe_anomaly_ghcn_handover.json`` bzw. Ctx.ghcn_handover),
  läuft seine Stufe-C-Quelle nur im Prüfmodus. Sie wird dann nicht exportiert; GHCN liefert das Land weiter.

Jahreswechsel ohne vollständige Neuberechnung
---------------------------------------------
Je Quelle wird die Historie als Tageswertreihen gespeichert (``stage_c/<key>_history_through_<Jahr>``). Beim Wechsel
fehlt nur der Stand für das neue Abschlussjahr: Der Vorjahresstand wird geladen und um das abgeschlossene Jahr
ergänzt (UK: eine ECA&D-Jahresabfrage; LU: das Jahr aus der ohnehin geladenen Datei). Ein Jahr wird erst
abgeschlossen, wenn die Quelle den 31.12. veröffentlicht hat; bis dahin meldet die Quelle "im Aufbau".
Fünf Klimareferenzen und vier Rekordrichtungen entstehen wie bei allen Quellen in ``europe_climate_engine``.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import gzip
import json
import math
import pickle
import threading
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

import europe_anomaly_sources as src
import europe_climate_engine as E
import update_europe_station_records as core

HISTORY_VERSION = 1
MAX_CLOSE_YEARS = 3                       # so viele fehlende Abschlussjahre werden nachgetragen, sonst Neuaufbau

# UK-Überlappungstest (MIDAS gegen ECA&D-UKMO im letzten MIDAS-Jahr)
UK_MIN_OVERLAP_DAYS = 180                 # je Element
UK_MIN_MATCH_SHARE = 0.95                 # Anteil |Differenz| <= 0,1 °C bei Versatz 0
UK_LAGS = (-1, 0, 1)

# GHCN-Vergleich im Prüfmodus: gleiche WMO-Nummer (GHCN-Kennung endet darauf) bis 10 km, sonst nächste Station bis 3 km
# (GHCN-Koordinaten sind oft auf Bogenminuten gerundet).
GHCN_MATCH_KM = 3.0
GHCN_WMO_MATCH_KM = 10.0


# =========================================================================== Historie je Quelle (Jahreswechsel)
def history_path(ctx: src.Ctx, key: str, through: int) -> Path:
    return ctx.cache_dir / "stage_c" / f"{key}_history_through_{through}_v{HISTORY_VERSION}.pkl.gz"


def load_history(ctx: src.Ctx, key: str, through: int) -> Optional[dict]:
    path = history_path(ctx, key, through)
    if not path.exists():
        return None
    try:
        payload = src._load_pickle(path)
    except Exception as exc:
        ctx.log(f"{key}: Historienstand {path.name} unlesbar ({exc}); wird ersetzt.")
        return None
    if (not isinstance(payload, dict) or payload.get("version") != HISTORY_VERSION
            or payload.get("through") != through or not payload.get("series")):
        return None
    return payload


def save_history(ctx: src.Ctx, key: str, payload: dict) -> None:
    src._atomic_pickle(history_path(ctx, key, payload["through"]), payload)


def new_history(through: int, series: Dict[str, E.Series], stations: Dict[str, Any], base: dict) -> dict:
    return {"version": HISTORY_VERSION, "through": through, "series": series, "stations": stations,
            "base": base, "closed": {}, "created_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}


def only_year(ser: E.Series, year: int) -> Optional[E.Series]:
    if year not in ser.y:
        return None
    out = E.Series()
    out.y = {year: ser.y[year]}
    return out


def add_closed_year(hist: dict, year: int, closed: dict) -> None:
    """closed = {"series": {sid: Series}, "stations": {...}, "info": {...}}; nur das Jahr ``year`` wird übernommen."""
    if year != hist["through"] + 1:
        raise ValueError(f"Abschlussjahr {year} passt nicht an Historie bis {hist['through']}.")
    series = hist["series"]
    for sid, ser in closed.get("series", {}).items():
        part = only_year(ser, year)
        if part is None:
            continue
        if sid in series:
            series[sid].merge(part)
        else:
            series[sid] = part
    for sid, meta in closed.get("stations", {}).items():
        hist["stations"].setdefault(sid, meta)
    hist["closed"][year] = dict(closed.get("info", {}))
    hist["through"] = year


def ensure_history(ctx: src.Ctx, key: str, *, build_full: Callable[[int], dict],
                   close_year: Callable[[int, dict], dict]) -> dict:
    """Historie bis ctx.cutoff. Vorhandener Stand bis cutoff-k (k <= MAX_CLOSE_YEARS) wird um die fehlenden Jahre ergänzt.

    close_year(jahr, historie) liefert die Werte genau eines abgeschlossenen Jahres oder wirft BaselineIncomplete,
    solange die Quelle das Jahr nicht vollständig veröffentlicht hat. Jeder abgeschlossene Schritt wird sofort gespeichert.
    """
    target = ctx.cutoff
    if not ctx.forced(key):
        hist = load_history(ctx, key, target)
        if hist is not None:
            return hist
        for back in range(1, MAX_CLOSE_YEARS + 1):
            prev = load_history(ctx, key, target - back)
            if prev is None:
                continue
            ctx.log(f"{key}: Jahreswechsel – Historie bis {prev['through']} vorhanden, ergänze {prev['through'] + 1}–{target}.")
            for year in range(prev["through"] + 1, target + 1):
                add_closed_year(prev, year, close_year(year, prev))
                save_history(ctx, key, prev)
            return prev
    hist = build_full(target)
    if hist.get("through") != target:
        raise RuntimeError(f"{key}: Historie endet {hist.get('through')}, erwartet {target}.")
    save_history(ctx, key, hist)
    return hist


def engines_from_history(label: str, hist: dict) -> Dict[str, dict]:
    engines: Dict[str, dict] = {}
    for sid, ser in hist["series"].items():
        final = ser.to_final()
        if final is not None:
            engines[sid] = final
    if not engines:
        raise RuntimeError(f"{label}: Historie ohne verwertbare Tageswertreihe.")
    return engines


def engines_for(ctx: src.Ctx, res: src.SourceResult, *, build_full, close_year) -> Tuple[Dict[str, dict], Dict[str, Any], List[str]]:
    """Engine-Stand aus dem Engine-Cache (bis cutoff) oder aus der Historie; Rückgabe (engines, stations, notes)."""
    cached = src.load_engine_cache(ctx, res.key)
    if cached:
        return cached["engines"], dict(cached["stations"]), list(cached.get("notes", []))
    hist = ensure_history(ctx, res.key, build_full=build_full, close_year=close_year)
    engines = engines_from_history(res.label, hist)
    notes = list(hist.get("base", {}).get("notes", []))
    for year, info in sorted(hist.get("closed", {}).items()):
        if info.get("note"):
            notes.append(f"{year}: {info['note']}")
    src.save_engine_cache(ctx, res.key, engines, hist["stations"], notes)
    return engines, dict(hist["stations"]), notes


def current_from_days(sid: str, days: Iterable[Tuple[dt.date, Optional[int], Optional[int]]], year: int) -> Dict[str, dict]:
    """Tageswerte (Zehntelgrad) des laufenden Jahres im Format von SourceResult.current."""
    out = {"TMAX": {}, "TMIN": {}}
    for d, tx, tn in days:
        if d.year != year:
            continue
        mmdd, stamp = d.strftime("%m-%d"), d.year * 10000 + d.month * 100 + d.day
        if tx is not None:
            out["TMAX"][mmdd] = (tx, stamp)
        if tn is not None:
            out["TMIN"][mmdd] = (tn, stamp)
    return {sid: out} if (out["TMAX"] or out["TMIN"]) else {}


# =========================================================================== Luxemburg (MeteoLux Findel)
LU_PREFIX = "METEOLUX"


def lu_station(lu: Any) -> Dict[str, Any]:
    m = lu.station_meta()
    sid = f"{LU_PREFIX}:{m['id']}"
    return {sid: core.StationMeta(
        sid, float(m["lat"]), float(m["lon"]), round(float(m["elevation_m"]), 1), m["name"], lu.COUNTRY_CODE, lu.COUNTRY,
        lu.SOURCE,
        "MeteoLux-Tagesreihe Findel: DXT=TMAX, DNT=TMIN (23:46–23:45 UTC); leere/nichtnumerische und grob unplausible "
        "Werte, Tmin>Tmax und widersprüchliche Doppelzeilen werden verworfen. Keine Ersatzwerte.")}


def run_meteolux(ctx: src.Ctx, res: src.SourceResult) -> src.SourceResult:
    lu = src._import("update_meteolux_luxembourg_daily")
    text, info = lu.download_csv()
    days, stats = lu.parse_csv(text)
    if not days:
        raise RuntimeError("MeteoLux lieferte keine Tageswerte.")
    stations = lu_station(lu)
    sid = next(iter(stations))
    tenths = [(d, src._tenths(tx), src._tenths(tn)) for d, tx, tn in days]
    cov = lu.coverage(days)

    def series_upto(last_year: int, first_year: Optional[int] = None) -> E.Series:
        ser = E.Series()
        for d, tx, tn in tenths:
            if d.year <= last_year and (first_year is None or d.year >= first_year):
                ser.add(d.year, d.month, d.day, tx, tn)
        return ser

    def require_year(year: int) -> None:
        if not lu.year_complete(days, year):
            raise src.BaselineIncomplete(f"MeteoLux hat {year} noch nicht vollständig veröffentlicht (Datenstand "
                                         f"{cov['last_date']}); der Jahresabschluss folgt, sobald der 31.12. enthalten ist.")

    def build_full(target: int) -> dict:
        require_year(target)
        return new_history(target, {sid: series_upto(target)}, stations,
                           {"source_url": info.get("url"), "file_modified": info.get("last_modified"), "qc": dict(stats)})

    def close_year(year: int, hist: dict) -> dict:
        require_year(year)
        return {"series": {sid: series_upto(year, year)}, "stations": stations,
                "info": {"file_modified": info.get("last_modified"), "source_url": info.get("url")}}

    engines, cached_stations, notes = engines_for(ctx, res, build_full=build_full, close_year=close_year)
    stations.update({k: v for k, v in cached_stations.items() if k not in stations})
    notes = ["Eine Station (Findel, WMO 06590); Tageswerte 23:46–23:45 UTC.",
             f"MeteoLux ergänzt die Datei monatlich: Datenstand {cov['last_date']} (Datei vom {info.get('last_modified')})."]
    if ctx.baseline_only:
        return src._finish(res, ctx, engines, stations, {}, notes)
    current = current_from_days(sid, tenths, ctx.year)
    if not current:
        raise RuntimeError(f"MeteoLux: noch keine Tageswerte für {ctx.year} veröffentlicht (Datenstand {cov['last_date']}).")
    return src._finish(res, ctx, engines, stations, current, notes)


# =========================================================================== Vereinigtes Königreich (MIDAS + ECA&D)
UK_PREFIX = "MIDAS"
_UK_LOCK = threading.Lock()
UK_ELEV_KEYS = ("station_elevation", "src_elevation", "elevation", "height", "station_height", "elev")


def midas_last_data_year(hist_mod: Any) -> int:
    """MIDAS-Open-Version JJJJMM enthält Daten bis Ende des Vorjahres (z. B. 202607 -> 2025)."""
    return int(str(hist_mod.DATASET_VERSION)[:4]) - 1


@contextlib.contextmanager
def ecad_year(ecad: Any, probe: Any, hist_mod: Any, cache_dir: Path, year: int, midas_cutoff: int):
    """Den unveränderten ECA&D-Adapter für ein bestimmtes Jahr laufen lassen.

    Der Adapter ist auf 2026 und die MIDAS-Baseline bis 2025 festgelegt. Wie bei den Hooks werden nur Modulkonstanten
    für die Dauer des Aufrufs ersetzt (Jahr, Abfragezeitraum, Ausgabedateien, Pfad der MIDAS-Baseline), danach
    wiederhergestellt. Die Funktionen und Qualitätsregeln des Adapters bleiben unverändert.
    """
    baseline_file = hist_mod.baseline_path(cache_dir, midas_cutoff)
    overrides = [
        (ecad, "YEAR", year),
        (ecad, "QUERY_START", f"{year}-01-01T00:00:00Z"),
        (ecad, "QUERY_END", f"{year}-12-31T23:59:59Z"),
        (ecad, "MIDAS_BASELINE_NAME", baseline_file.name),
        (ecad, "OUTPUT_NAME", f"metoffice_uk_ecad_current_{year}_m{midas_cutoff}_v{ecad.FORMAT_VERSION}.pkl.gz"),
        (ecad, "STATUS_NAME", f"metoffice_uk_ecad_current_{year}_m{midas_cutoff}_status.json"),
        (ecad, "HISTORICAL_SOURCE", f"Met Office MIDAS Open through {midas_cutoff}"),
        (probe, "MIDAS_CACHE", baseline_file),
        (probe, "YEAR_START", year * 10000 + 101),
    ]
    with _UK_LOCK:
        saved = [(mod, name, getattr(mod, name)) for mod, name, _ in overrides]
        try:
            for mod, name, value in overrides:
                setattr(mod, name, value)
            yield
        finally:
            for mod, name, value in saved:
                setattr(mod, name, value)


def ecad_fetch(ctx: src.Ctx, mods: Tuple[Any, Any, Any], year: int, midas_cutoff: int) -> dict:
    hist_mod, ecad, probe = mods
    with ecad_year(ecad, probe, hist_mod, ctx.adapters_dir, year, midas_cutoff):
        path = ecad.build_current(ctx.adapters_dir)
    payload = ecad.load_pickle_gzip(path)
    if not isinstance(payload, dict) or payload.get("complete") is not True or payload.get("year") != year:
        raise RuntimeError(f"ECA&D-UKMO-Abruf für {year} unvollständig.")
    return payload


def _year_values(ser: Optional[E.Series], year: int) -> Tuple[Dict[int, int], Dict[int, int]]:
    """{Tagesindex im Jahr: Zehntelgrad} für Tmax und Tmin (Tagesindex = laufender Tag, damit Versätze rechenbar sind)."""
    tx: Dict[int, int] = {}
    tn: Dict[int, int] = {}
    if ser is None or year not in ser.y:
        return tx, tn
    for y, m, d, vx, vn in ser.items():
        if y != year:
            continue
        k = dt.date(y, m, d).toordinal()
        if vx is not None:
            tx[k] = vx
        if vn is not None:
            tn[k] = vn
    return tx, tn


def _match(a: Dict[int, int], b: Dict[int, int], lag: int) -> Tuple[int, int, int, float]:
    """(Überlappung, exakt gleich, |Diff| <= 1 Zehntel, mittlere Differenz b-a) bei Versatz ``lag`` Tage für b."""
    n = same = close = 0
    diff_sum = 0
    for k, va in a.items():
        vb = b.get(k + lag)
        if vb is None:
            continue
        n += 1
        d = vb - va
        diff_sum += d
        same += d == 0
        close += abs(d) <= 1
    return n, same, close, (diff_sum / n if n else 0.0)


def overlap_check(midas: Optional[E.Series], ecad_ser: Optional[E.Series], year: int) -> dict:
    """Nachweis "dieselbe Station, vergleichbare Messgröße": Tageswerte beider Quellen im Überlappungsjahr."""
    mx, mn = _year_values(midas, year)
    ex, en = _year_values(ecad_ser, year)
    out: dict = {"year": year}
    reasons = []
    for label, a, b in (("tmax", mx, ex), ("tmin", mn, en)):
        per_lag = {}
        for lag in UK_LAGS:
            n, same, close, mean = _match(a, b, lag)
            per_lag[lag] = {"n": n, "exact": same, "close": close, "share": (close / n if n else 0.0), "mean_diff": round(mean / 10.0, 3)}
        best = max(UK_LAGS, key=lambda lg: (per_lag[lg]["share"], per_lag[lg]["n"], lg == 0))
        z = per_lag[0]
        out[label] = {"n": z["n"], "share_within_0_1": round(z["share"], 4), "exact": z["exact"],
                      "mean_diff_c": z["mean_diff"], "best_lag": best,
                      "share_by_lag": {str(lg): round(v["share"], 4) for lg, v in per_lag.items()}}
        if z["n"] < UK_MIN_OVERLAP_DAYS:
            reasons.append(f"{label}: nur {z['n']} gemeinsame Tage")
        elif best != 0:
            reasons.append(f"{label}: beste Übereinstimmung bei {best:+d} Tag(en) Versatz")
        elif z["share"] < UK_MIN_MATCH_SHARE:
            reasons.append(f"{label}: nur {z['share']:.1%} der Tage innerhalb 0,1 °C")
    out["accepted"] = not reasons
    out["reasons"] = reasons
    return out


def uk_meta_from_details(probe: Any, key: str, detail: dict, source_label: str) -> Optional[core.StationMeta]:
    dmeta = detail.get("dataset_metadata", {}) if isinstance(detail, dict) else {}
    lat = probe.recursively_find_number(dmeta, ("latitude", "station_latitude", "src_latitude", "lat"))
    lon = probe.recursively_find_number(dmeta, ("longitude", "station_longitude", "src_longitude", "lon"))
    if lat is None or lon is None or not (49.0 <= lat <= 61.5) or not (-9.5 <= lon <= 2.5):
        return None
    elev = probe.recursively_find_number(dmeta, UK_ELEV_KEYS)
    sid = f"{UK_PREFIX}:{key}"
    return core.StationMeta(
        sid, round(lat, 5), round(lon, 5), None if elev is None or not math.isfinite(elev) else round(elev, 1),
        str(detail.get("name") or key), "UK", "Vereinigtes Königreich", source_label,
        "Met Office MIDAS Open (qc-version-1, 09-09 UTC; 24-h-Werte oder beide 12-h-Hälften). Laufendes Jahr und "
        "Jahresabschlüsse nach dem letzten MIDAS-Jahr: ECA&D non-blended UKMO TX9/TN9, nur Qualitätsflag 0, nur Stationen "
        "mit bestandenem Überlappungstest gegen MIDAS. Keine Ersatzwerte, kein Blending.")


def uk_validation_path(ctx: src.Ctx, midas_cutoff: int) -> Path:
    return ctx.cache_dir / "stage_c" / f"metoffice_uk_overlap_midas{midas_cutoff}_v{HISTORY_VERSION}.json"


def load_uk_validation(ctx: src.Ctx, key: str, midas_cutoff: int) -> Optional[dict]:
    path = uk_validation_path(ctx, midas_cutoff)
    if not path.exists() or ctx.forced(key):
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if data.get("midas_cutoff") != midas_cutoff or "stations" not in data or not data.get("accepted"):
        return None
    return data


def uk_validation(ctx: src.Ctx, key: str, mods: Tuple[Any, Any, Any], midas_cutoff: int,
                  midas_series: Dict[str, E.Series]) -> dict:
    """Überlappungstest im letzten MIDAS-Jahr; Ergebnis je MIDAS-Baseline gespeichert."""
    path = uk_validation_path(ctx, midas_cutoff)
    src.install_hungary_hooks(mods[0])                       # consume_day(rec, d, tmin, tmax, provenance) des MIDAS-Moduls
    payload = ecad_fetch(ctx, mods, midas_cutoff, midas_cutoff)
    stations = {}
    for midas_key, rec in payload.get("records", {}).items():
        sid = f"{UK_PREFIX}:{midas_key}"
        check = overlap_check(midas_series.get(sid), rec.get("_pk"), midas_cutoff)
        cw = payload.get("station_details", {}).get(midas_key, {}).get("crosswalk", {})
        check["crosswalk"] = {k: cw.get(k) for k in ("method", "distance_km", "name_similarity")}
        check["eca_staid"] = payload.get("station_details", {}).get(midas_key, {}).get("eca_staid")
        stations[midas_key] = check
    accepted = sorted(k for k, v in stations.items() if v["accepted"])
    data = {"midas_cutoff": midas_cutoff, "overlap_year": midas_cutoff, "rules": {
                "min_overlap_days": UK_MIN_OVERLAP_DAYS, "min_share_within_0_1C": UK_MIN_MATCH_SHARE, "lags_tested": list(UK_LAGS)},
            "candidates": len(stations), "accepted": accepted,
            "created_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "stations": stations}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    if not accepted:
        raise RuntimeError(f"Keine ECA&D-UKMO-Station besteht den Überlappungstest gegen MIDAS {midas_cutoff} "
                           f"({len(stations)} Kandidaten); Details: {path.name}.")
    return data


def run_metoffice_uk(ctx: src.Ctx, res: src.SourceResult) -> src.SourceResult:
    hist_mod = src._import("update_metoffice_uk_midas_station_cache")
    ecad = src._import("update_metoffice_uk_ecad_current")
    probe = src._import("test_ecad_uk_2026")
    allsrc = src._allsrc()
    mods = (hist_mod, ecad, probe)
    midas_last = midas_last_data_year(hist_mod)
    midas_cutoff = min(ctx.cutoff, midas_last)
    label = f"Met Office MIDAS Open v{hist_mod.DATASET_VERSION} + ECA&D UKMO TX9/TN9"
    state: dict = {}

    def midas_base() -> Tuple[Dict[str, E.Series], Dict[str, Any]]:
        if "series" in state:
            return state["series"], state["stations"]
        src.install_hungary_hooks(hist_mod)
        hist_mod.build_baseline(ctx.adapters_dir, midas_cutoff, force=ctx.forced(res.key), workers=max(1, ctx.workers),
                                max_runtime_minutes=ctx.max_runtime_minutes)
        path = hist_mod.baseline_path(ctx.adapters_dir, midas_cutoff)
        if not hist_mod.valid_final(path, midas_cutoff):
            raise src.BaselineIncomplete(f"MIDAS-Baseline bis {midas_cutoff} im Aufbau; nächster Lauf setzt fort.")
        base = hist_mod.load_pickle_gzip(path)
        records = base.get("records", {})
        series = {f"{UK_PREFIX}:{k}": rec.pop("_pk") for k, rec in records.items() if isinstance(rec, dict) and rec.get("_pk") is not None}
        src._check_capture("MIDAS", len(records), len(series))
        stations = {}
        for k, detail in base.get("station_details", {}).items():
            meta = uk_meta_from_details(probe, k, detail, label)
            if meta is not None:
                stations[meta.id] = meta
        state.update(series=series, stations=stations, quality_note=base.get("quality_note"))
        return series, stations

    def validation() -> dict:
        if "validation" not in state:
            cached = load_uk_validation(ctx, res.key, midas_cutoff)
            if cached is None:
                series, _ = midas_base()
                cached = uk_validation(ctx, res.key, mods, midas_cutoff, series)
            state["validation"] = cached
        return state["validation"]

    def close_year(year: int, hist: dict) -> dict:
        if year <= midas_cutoff:
            raise RuntimeError(f"Jahr {year} liegt in MIDAS ({midas_cutoff}); kein ECA&D-Abschluss nötig.")
        accepted = set(validation()["accepted"])
        src.install_hungary_hooks(hist_mod)
        payload = ecad_fetch(ctx, mods, year, midas_cutoff)
        if str(payload.get("last_date") or "") < f"{year}-12-31":
            raise src.BaselineIncomplete(f"ECA&D-UKMO hat {year} noch nicht vollständig veröffentlicht (Datenstand "
                                         f"{payload.get('last_date')}); Jahresabschluss folgt.")
        series = {f"{UK_PREFIX}:{k}": rec["_pk"] for k, rec in payload.get("records", {}).items()
                  if k in accepted and rec.get("_pk") is not None}
        return {"series": series, "stations": {},
                "info": {"source": "ECA&D non-blended UKMO TX9/TN9 (q=0)", "stations": len(series),
                         "note": f"Jahr aus ECA&D-UKMO TX9/TN9 ({len(series)} geprüfte Stationen), MIDAS reicht bis {midas_cutoff}."}}

    def build_full(target: int) -> dict:
        series, stations = midas_base()
        hist = new_history(midas_cutoff, {k: v.copy() for k, v in series.items()}, dict(stations),
                           {"midas_version": hist_mod.DATASET_VERSION, "midas_cutoff": midas_cutoff,
                            "notes": [f"Historie: Met Office MIDAS Open v{hist_mod.DATASET_VERSION} bis {midas_cutoff} (09-09 UTC)."]})
        for year in range(midas_cutoff + 1, target + 1):
            add_closed_year(hist, year, close_year(year, hist))
        return hist

    engines, stations, notes = engines_for(ctx, res, build_full=build_full, close_year=close_year)
    if midas_cutoff < midas_last and ctx.cutoff >= midas_last:
        notes.append(f"Neuere MIDAS-Version v{hist_mod.DATASET_VERSION} verfügbar; Neuaufbau mit --force-baseline {res.key}.")
    if ctx.baseline_only:
        return src._finish(res, ctx, engines, stations, {}, notes)

    accepted = set(validation()["accepted"])
    src.uninstall_hooks()                                   # laufendes Jahr: unveränderte Adapter ohne Reihen-Erfassung
    payload = ecad_fetch(ctx, mods, ctx.year, midas_cutoff)
    records = {k: r for k, r in payload.get("records", {}).items() if k in accepted}
    current = allsrc.compact_records_to_core_current(records, prefix=UK_PREFIX)
    if not current:
        raise RuntimeError(f"ECA&D-UKMO lieferte für {ctx.year} keine Werte geprüfter Stationen.")
    dropped = len(payload.get("records", {})) - len(records)
    notes = notes + [
        f"Laufendes Jahr: ECA&D non-blended UKMO TX9/TN9, nur Qualitätsflag 0; {len(records)} Stationen mit bestandenem "
        f"Überlappungstest gegen MIDAS {midas_cutoff}" + (f", {dropped} ohne bestandenen Test ausgelassen." if dropped else "."),
        "Tagesdefinition Met Office 09-09 UTC: Tmax gilt für den Tag, an dessen 09 UTC das Fenster beginnt, Tmin für den Tag, an dem es endet."]
    return src._finish(res, ctx, engines, stations, current, notes)


# =========================================================================== Prüfbericht (GHCN-Übergabe)
def fetch_ghcn_current(ctx: src.Ctx, codes: Iterable[str]) -> Tuple[Dict[str, Any], Dict[str, dict]]:
    """GHCN-Stationen und laufendes Jahr nur für die angegebenen Länder (für den Vergleich im Prüfmodus)."""
    codes = set(codes)
    stations = {sid: m for sid, m in ctx.ghcn_all().items() if m.country_code in codes}
    if not stations:
        return {}, {}
    return stations, core.parse_current_ghcn_year(ctx.year, stations)


def _km(a: Any, b: Any) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(min(1.0, h)))


def _latest(current: Dict[str, dict]) -> Optional[str]:
    stamps = [v[1] for cur in current.values() for el in ("TMAX", "TMIN") for v in cur.get(el, {}).values()]
    if not stamps:
        return None
    s = str(max(stamps))
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}"


def national_wmo(sid: str) -> Optional[str]:
    """WMO-Nummer einer nationalen Station, soweit sie aus der Kennung hervorgeht (MeteoLux: METEOLUX:06590)."""
    prefix, _, raw = sid.partition(":")
    return raw if prefix == LU_PREFIX and raw.isdigit() and len(raw) == 5 else None


def compare_with_ghcn(res: src.SourceResult, ghcn_stations: Dict[str, Any], ghcn_current: Dict[str, dict]) -> dict:
    """Gleiche Station in GHCN (WMO-Nummer, sonst Entfernung): Tageswerte des laufenden Jahres an gemeinsamen Tagen vergleichen."""
    pairs = []
    for sid, cur in res.current.items():
        meta = res.stations.get(sid)
        if meta is None:
            continue
        near = sorted(((_km(meta, g), gid) for gid, g in ghcn_stations.items() if gid in ghcn_current), key=lambda x: x[0])
        wmo = national_wmo(sid)
        by_wmo = [(d, g) for d, g in near if wmo and g.endswith(wmo) and d <= GHCN_WMO_MATCH_KM]
        if by_wmo:
            (dist, gid), how = by_wmo[0], "WMO"
        elif near and near[0][0] <= GHCN_MATCH_KM:
            (dist, gid), how = near[0], "Entfernung"
        else:
            continue
        row = {"station": sid, "name": meta.name, "ghcn": gid, "distance_km": round(dist, 2), "match": how}
        for el in ("TMAX", "TMIN"):
            a, b = cur.get(el, {}), ghcn_current[gid].get(el, {})
            common = sorted(set(a) & set(b))
            diffs = [a[m][0] - b[m][0] for m in common]
            row[el.lower()] = {
                "n": len(diffs),
                "share_within_0_1": round(sum(abs(x) <= 1 for x in diffs) / len(diffs), 4) if diffs else None,
                "mean_diff_c": round(sum(diffs) / len(diffs) / 10.0, 3) if diffs else None,
                "max_abs_diff_c": round(max(abs(x) for x in diffs) / 10.0, 1) if diffs else None,
                "only_national": len(set(a) - set(b)), "only_ghcn": len(set(b) - set(a))}
        pairs.append(row)
    return {"pairs": pairs, "national_latest": _latest(res.current), "ghcn_latest": _latest(ghcn_current),
            "ghcn_stations_with_data": len(ghcn_current)}


def stage_c_report(ctx: src.Ctx, shadow: List[src.SourceResult], ghcn_res: Optional[src.SourceResult],
                   fetch: Optional[Callable] = None) -> dict:
    """Prüfbericht je Stufe-C-Quelle im Prüfmodus. Entscheidet nichts: die Freigabe erfolgt in der Übergabeliste."""
    fetch = fetch or fetch_ghcn_current
    out = {"year": ctx.year, "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "handover": sorted(ctx.ghcn_handover), "sources": []}
    codes_of = lambda r: tuple(src.SPEC_BY_KEY[r.key].ghcn_codes) if r.key in src.SPEC_BY_KEY else ()
    ghcn_data: dict = {}

    def ghcn_for(codes: Tuple[str, ...]) -> Tuple[Dict[str, Any], Dict[str, dict]]:
        """GHCN-Stationen und laufendes Jahr; ohne GHCN-Ergebnis im Lauf genau ein Abruf für alle Prüfländer."""
        if ghcn_res is not None and ghcn_res.status == "ok":
            gst = {k: m for k, m in ghcn_res.stations.items() if m.country_code in codes}
            return gst, {k: v for k, v in ghcn_res.current.items() if k in gst}
        if "all" not in ghcn_data:
            wanted = sorted({c for r in shadow if r.status == "ok" and r.current for c in codes_of(r)})
            ghcn_data["all"] = fetch(ctx, wanted)
        gst_all, gcur_all = ghcn_data["all"]
        gst = {k: m for k, m in gst_all.items() if m.country_code in codes}
        return gst, {k: v for k, v in gcur_all.items() if k in gst}

    for res in shadow:
        codes = codes_of(res)
        entry = {"key": res.key, "label": res.label, "ghcn_codes": list(codes), "status": res.status, "message": res.message,
                 "stations": len(res.stations), "engines": len(res.engines), "current_stations": len(res.current),
                 "notes": list(res.notes)}
        if res.engines:
            entry["normals_by_reference"] = {
                key: sum(1 for e in res.engines.values() if any(E.normal_hundredths(e.get("TMAX"), ri, p) is not None for p in (0, 182)))
                for ri, key in enumerate(E.REF_KEYS)}
        checks = []
        if res.status != "ok":
            checks.append(f"Quelle nicht ok ({res.status})")
        if res.status == "ok" and res.current and codes:
            try:
                gst, gcur = ghcn_for(codes)
                cmp = compare_with_ghcn(res, gst, gcur)
                entry["ghcn_comparison"] = cmp
                if not cmp["pairs"]:
                    checks.append("keine gleiche Station in GHCN gefunden (Vergleich nicht möglich)")
                for p in cmp["pairs"]:
                    for el in ("tmax", "tmin"):
                        v = p[el]
                        if v["n"] and (v["share_within_0_1"] < 0.9 or abs(v["mean_diff_c"]) > 0.2):
                            checks.append(f"{p['name']} {el}: {v['share_within_0_1']:.0%} innerhalb 0,1 °C, "
                                          f"mittlere Differenz {v['mean_diff_c']:+.2f} °C")
                nl, gl = cmp["national_latest"], cmp["ghcn_latest"]
                if nl and gl and nl < gl:
                    lag = (dt.date.fromisoformat(gl) - dt.date.fromisoformat(nl)).days
                    entry["timeliness_warning"] = f"nationaler Datenstand {nl} liegt {lag} Tage hinter GHCN ({gl})"
            except Exception as exc:                                    # Vergleich ist Information, kein Abbruchgrund
                checks.append(f"GHCN-Vergleich nicht möglich: {type(exc).__name__}: {exc}")
        entry["open_points"] = checks
        entry["ready_for_handover"] = res.status == "ok" and not checks
        out["sources"].append(entry)
    return out


def write_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=False, default=str), encoding="utf-8")


def load_handover(path: Path) -> frozenset:
    """Freigegebene GHCN-Ländercodes (FIPS wie im GHCN-Stationsverzeichnis, z. B. LU, UK)."""
    if not path.exists():
        return frozenset()
    data = json.loads(path.read_text(encoding="utf-8"))
    countries = data.get("countries", {})
    if not isinstance(countries, dict):
        raise ValueError(f"{path}: 'countries' muss ein Objekt sein.")
    for code, entry in countries.items():
        spec = src.SPEC_BY_KEY.get(str(entry.get("source", "")) if isinstance(entry, dict) else "")
        if spec is None or code not in spec.ghcn_codes:
            raise ValueError(f"{path}: Land {code} verweist auf keine passende Stufe-C-Quelle.")
    return frozenset(countries)
