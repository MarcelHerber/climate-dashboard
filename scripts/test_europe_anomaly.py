#!/usr/bin/env python3
"""Offline-Tests für den Europa-Anomaliemonitor (Quellenschicht, Export, Fortsetzbarkeit).

Aufruf:  python test_europe_anomaly.py           (oder: python update_europe_anomaly_map.py --self-test)

Die Tests brauchen keine Netzverbindung. Sie bauen synthetische Rohdaten im Originalformat jedes Adapters,
lassen sie durch die UNVERÄNDERTEN Adapter-Funktionen laufen und prüfen:
  1. Mit Hook liefert jeder Adapter exakt dieselben Ergebnisse wie ohne Hook (nur der Schlüssel ``_pk`` kommt hinzu).
  2. Die erfasste Tageswertreihe entspricht den Eingangsdaten (inklusive Qualitätsregeln des Adapters).
  3. Die Engine-Rekorde stimmen mit den Rekorden des bestehenden Europa-Skripts überein.
  4. Klimamittel und Abdeckungsregel stimmen mit einer unabhängigen Brute-Force-Rechnung überein.
  5. Eine unterbrochene Baseline führt nach der Fortsetzung zum selben Ergebnis wie ein durchgehender Lauf.
Fehlende Adapter-Module werden übersprungen (und gemeldet), nie stillschweigend als bestanden gezählt.
"""
from __future__ import annotations

import calendar
import csv
import datetime as dt
import gzip
import importlib
import importlib.util
import io
import copy
import json
from collections import Counter
import math
import pickle
import random
import re
import sys
import tempfile
import types
import zipfile
from datetime import date
from pathlib import Path

import europe_anomaly_map as emap
import europe_anomaly_sources as src
import europe_climate_engine as E
import update_europe_station_records as core

SKIPPED: list = []
PASSED: list = []


# =========================================================================== Hilfen
def have(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def stub_missing_modules() -> list:
    """Nur für Tests: Module der Länder, die nicht Teil dieses Laufs sind, durch leere Platzhalter ersetzen,
    damit update_europe_station_records_all_sources importierbar ist (Metadaten-Konverter)."""
    if not have("update_europe_station_records_all_sources"):
        return []
    text = Path(importlib.util.find_spec("update_europe_station_records_all_sources").origin).read_text(encoding="utf-8")
    stubbed = []
    for name in re.findall(r"^import (update_\w+) as \w+", text, re.M):
        if not have(name) and name not in sys.modules:
            mod = types.ModuleType(name)
            mod.SOURCE = "STUB"
            sys.modules[name] = mod
            stubbed.append(name)
    return stubbed


def synth(y0: int, y1: int, seed: int, gap: float = 0.02, half_missing: float = 0.01) -> dict:
    """{date: (tx|None, tn|None)} in Zehntelgrad; mit Lücken, einseitigen Lücken und Schalttagen."""
    rnd = random.Random(seed)
    out = {}
    d = date(y0, 1, 1)
    while d.year <= y1:
        base = 110 + 90 * math.sin((d.timetuple().tm_yday - 105) / 365.25 * 2 * math.pi) + (d.year - y0) * 0.4
        tx = int(base) + rnd.randint(-45, 45)
        tn = tx - 75 + rnd.randint(-15, 15)
        r = rnd.random()
        if r < gap:
            pass                                              # Tag fehlt ganz
        elif r < gap + half_missing:
            out[d] = (tx, None) if rnd.random() < 0.5 else (None, tn)
        else:
            out[d] = (tx, tn)
        d += dt.timedelta(days=1)
    return out


def strip_pk(x):
    if isinstance(x, dict):
        return {k: strip_pk(v) for k, v in x.items() if k != "_pk"}
    return x


def upto(series: dict, year: int = 2025) -> dict:
    """Nur Tage bis einschließlich year (Baseline-Cutoff)."""
    return {d: v for d, v in series.items() if d.year <= year}


def series_dict(ser: E.Series) -> dict:
    return {date(y, m, d): (tx, tn) for y, m, d, tx, tn in ser.items()}


def only_present(series: dict, years=None) -> dict:
    out = {}
    for d, (tx, tn) in series.items():
        if (years is None or years(d.year)) and (tx is not None or tn is not None):
            out[d] = (tx, tn)
    return out


def brute_normal(series: dict, ref_index: int, element: int, mmdd: str):
    """Unabhängige Referenz (Tmax: element=0, Tmin: 1) -> (qualifizierende Jahre, Klimamittel in Hundertsteln|None)."""
    a, b = E.REFERENCES[ref_index]
    pos = E.POS[mmdd]
    window = [E._MD[(pos + o) % 366] for o in range(-7, 8)]
    ok = 0
    total = n = 0
    for year in range(a, b + 1):
        valid = 0
        for m, d in window:
            try:
                key = date(year, m, d)
            except ValueError:
                continue
            v = series.get(key, (None, None))[element]
            if v is not None:
                valid += 1
                total += v
                n += 1
        if valid >= 12:
            ok += 1
    nrm = int(math.floor(total * 10.0 / n + 0.5)) if ok >= 20 and n else None
    return ok, nrm


def check_engine_against_series(final: dict, series: dict, ref_index: int = E.DEFAULT_REF_INDEX, step: int = 1) -> None:
    """Engine == Brute-Force für Tmax/Tmin an (jedem step-ten) Kalendertag, plus Rekorde und Messjahre."""
    for i in range(0, 366, step):
        mmdd = E.CYCLE[i]
        for el, name in ((0, "TMAX"), (1, "TMIN")):
            ok, nrm = brute_normal(series, ref_index, el, mmdd)
            assert E.qualifying_years_at(final[name], ref_index, i) == ok, (name, mmdd)
            assert E.normal_hundredths(final[name], ref_index, i) == nrm, (name, mmdd)
            vals = [(d, v[el]) for d, v in series.items() if v[el] is not None and d.strftime("%m-%d") == mmdd]
            assert E.observed_years_at(final[name], i) == len(vals), (name, mmdd)
            if vals:
                hi = E.record_at(final[name], "hi", i)
                lo = E.record_at(final[name], "lo", i)
                assert hi[0] == max(v for _, v in vals) and lo[0] == min(v for _, v in vals), (name, mmdd)
                first_hi = min(d for d, v in vals if v == hi[0])
                first_lo = min(d for d, v in vals if v == lo[0])
                assert hi[1] == int(first_hi.strftime("%Y%m%d")) and lo[1] == int(first_lo.strftime("%Y%m%d"))
                assert hi[2] == sum(1 for _, v in vals if v == hi[0]) and lo[2] == sum(1 for _, v in vals if v == lo[0])


def check_engine_vs_core_state(final: dict, state: dict, compare_dates: bool = True) -> None:
    """Die Rekorde der Engine (Tmax hoch, Tmin tief) sind die des bestehenden Europa-Skripts.

    compare_dates=False nur für Belgien: Der Adapter speichert Hundertstelgrad, die Engine Zehntelgrad. Der Rekordwert
    (auf Zehntel gerundet) ist identisch, bei Gleichstand im Zehntel kann das erste Datum abweichen."""
    for mmdd in E.CYCLE:
        pos = E.POS[mmdd]
        for name, which in (("TMAX", "hi"), ("TMIN", "lo")):
            c = state[name]["cal"].get(mmdd)
            r = E.record_at(final[name], which, pos)
            if c and r:
                assert (c[0], c[1] if compare_dates else None) == (r[0], r[1] if compare_dates else None), (name, mmdd, c, r)
            else:
                assert c is None and r is None, (name, mmdd, c, r)
    assert max(r[0] for r in (E.record_at(final["TMAX"], "hi", p) for p in range(366)) if r) == state["TMAX"]["abs"][0]
    assert min(r[0] for r in (E.record_at(final["TMIN"], "lo", p) for p in range(366)) if r) == state["TMIN"]["abs"][0]


def check_engine_vs_compact(final: dict, rec: dict, decimals_to_tenths=lambda v: int(round(float(v) * 10.0)),
                            compare_dates: bool = True) -> None:
    """Gegen kompakte Adapter-Rekorde (calendar_tmax/-tmin mit [wert, iso-datum]).

    compare_dates=False nur bei Eingaben mit mehr als einer Dezimalstelle: Frost vergleicht den ungerundeten neuen Wert mit dem
    gerundeten gespeicherten, bei Gleichstand im Zehntel kann das Datum dort vom (frühesten) Datum der Engine abweichen."""
    iso = lambda r: f"{r[1] // 10000:04d}-{r[1] // 100 % 100:02d}-{r[1] % 100:02d}"
    for mmdd in E.CYCLE:
        pos = E.POS[mmdd]
        for name, key, which in (("TMAX", "calendar_tmax", "hi"), ("TMIN", "calendar_tmin", "lo")):
            c = rec[key].get(mmdd)
            r = E.record_at(final[name], which, pos)
            if c and r:
                assert decimals_to_tenths(c[0]) == r[0], (name, mmdd, c, r)
                assert not compare_dates or c[1] == iso(r), (name, mmdd, c, r)
            else:
                assert c is None and r is None, (name, mmdd, c, r)


def passed(name: str) -> None:
    PASSED.append(name)
    print(f"  ok  {name}")


def skipped(name: str, why: str) -> None:
    SKIPPED.append((name, why))
    print(f"  --  {name}: ÜBERSPRUNGEN ({why})")


# =========================================================================== Core: DWD, GHCN, Météo-France
def make_dwd_zip(series: dict) -> bytes:
    lines = ["STATIONS_ID;MESS_DATUM;QN_3;TMK;TXK;TNK;eor"]
    for d in sorted(series):
        tx, tn = series[d]
        f = lambda v: "-999" if v is None else f"{v / 10:.1f}"
        lines.append(f"1;{d:%Y%m%d};10;0.0;{f(tx)};{f(tn)};eor")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("produkt_klima_tag_19500101_20261231_00001.txt", "\n".join(lines) + "\n")
        zf.writestr("Metadaten_Geographie_00001.txt", "ignored;file\n")
    return buf.getvalue()


def make_dly(series: dict, sid: str = "AU000011111", flagged: set = frozenset()) -> bytes:
    by = {}
    for d, (tx, tn) in series.items():
        for el, v in (("TMAX", tx), ("TMIN", tn)):
            if v is not None:
                by.setdefault((d.year, d.month, el), {})[d.day] = v
    out = []
    for (y, m, el), days in sorted(by.items()):
        cells = []
        for day in range(1, 32):
            if day in days:
                q = "X" if (el, y, m, day) in flagged else " "
                cells.append(f"{days[day]:5d} {q} ")
            else:
                cells.append(f"{-9999:5d}   ")
        out.append(f"{sid}{y:04d}{m:02d}{el}" + "".join(cells))
    return ("\n".join(out) + "\n").encode("ascii")


def make_mf_gz(rows: list) -> bytes:
    """rows: (num_poste, lat, lon, date, tx, qtx, tn, qtn) mit Werten in Zehntelgrad|None."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\n")
    w.writerow(["NUM_POSTE", "NOM_USUEL", "LAT", "LON", "ALTI", "AAAAMMJJ", "TN", "QTN", "TX", "QTX"])
    for num, lat, lon, d, tx, qtx, tn, qtn in rows:
        f = lambda v: "" if v is None else f"{v / 10:.1f}"
        w.writerow([num, f"ST{num}", lat, lon, 100, f"{d:%Y%m%d}", f(tn), qtn, f(tx), qtx])
    raw = gzip.compress(buf.getvalue().encode("utf-8"))
    return raw


def test_core_dwd() -> None:
    series = synth(1950, 2025, 11)
    data = make_dwd_zip(series)
    unhooked = core.parse_dwd_product_bytes(data, cutoff_year=2025)
    src.install_core_hooks()
    try:
        hooked = core.parse_dwd_product_bytes(data, cutoff_year=2025)
        assert strip_pk(hooked) == strip_pk(unhooked) and strip_pk(hooked) == unhooked
        ser = hooked["_pk"]
        assert series_dict(ser) == only_present(series)
        final = ser.to_final()
        check_engine_against_series(final, series, step=7)
        check_engine_against_series(final, series, ref_index=E.REF_KEYS.index("1961_1990"), step=37)
        check_engine_vs_core_state(final, unhooked)
        # cutoff und laufendes Jahr: keine Reihe, Ergebnis unverändert
        cur_u = _plain(lambda: core.parse_dwd_product_bytes(data, exact_year=2025))
        cur_h = core.parse_dwd_product_bytes(data, exact_year=2025)
        assert cur_h == cur_u and "_pk" not in cur_h
        h2 = core.parse_dwd_product_bytes(data, cutoff_year=1999)
        assert max(y for y, *_ in h2["_pk"].items()) == 1999
    finally:
        src.uninstall_hooks()
    passed("DWD: Hook ändert nichts, Reihe + Klimamittel + Rekorde stimmen")


def _plain(fn):
    src.uninstall_hooks()
    try:
        return fn()
    finally:
        src.install_core_hooks()


def test_core_ghcn() -> None:
    series = synth(1940, 2026, 5)                                   # 2026 liegt hinter dem Cutoff 2025
    both = sorted(d for d, v in series.items() if v[0] is not None and v[1] is not None)
    d_x = next(d for d in both if d >= date(1990, 7, 15))          # Tmax-Wert mit Qualitätsflag
    d_n = next(d for d in both if d >= date(2003, 8, 12))          # Tmin-Wert mit Qualitätsflag
    flagged = {("TMAX", d_x.year, d_x.month, d_x.day), ("TMIN", d_n.year, d_n.month, d_n.day)}
    data = make_dly(series, flagged=flagged)
    unhooked = core.parse_dly_station(io.BytesIO(data), 2025)
    src.install_core_hooks()
    try:
        hooked = core.parse_dly_station(io.BytesIO(data), 2025)
        assert strip_pk(hooked) == unhooked
        expected = {d: v for d, v in only_present(upto(series)).items()}
        expected[d_x] = (None, expected[d_x][1])
        expected[d_n] = (expected[d_n][0], None)
        expected = {d: v for d, v in expected.items() if v != (None, None)}
        assert series_dict(hooked["_pk"]) == expected
        final = hooked["_pk"].to_final()
        check_engine_vs_core_state(final, unhooked)
        # Qualitätsflag-Test: der geflaggte Wert taucht nirgends auf
        ser = hooked["_pk"]
        assert ser.y[d_x.year][E._POS_TABLE[d_x.month * 32 + d_x.day]] == E.MISSING
        assert ser.y[d_n.year][366 + E._POS_TABLE[d_n.month * 32 + d_n.day]] == E.MISSING
        # echtes Stream-Objekt (wie im tar-Lauf): read() wird nur einmal aufgerufen
        stream = io.BufferedReader(io.BytesIO(data))
        assert strip_pk(core.parse_dly_station(stream, 2025)) == unhooked
        # nur leere Datei -> keine Reihe, kein Fehler
        empty = core.parse_dly_station(io.BytesIO(b""), 2025)
        assert "_pk" not in empty
    finally:
        src.uninstall_hooks()
    passed("GHCN: Qualitätsflags wie im Core, Reihe + Rekorde stimmen, Stream-Verhalten")


def test_core_meteofrance() -> None:
    sA = synth(1950, 1989, 21)
    sB = synth(1990, 2026, 22)                                      # 2026 liegt hinter dem Cutoff 2025
    full = {**sA, **sB}

    def rows_for(num: str, series: dict, lat="45.0", lon="2.0"):
        out = []
        for d, (tx, tn) in series.items():
            qtx, qtn = ("0", "1")
            out.append((num, lat, lon, d, tx, qtx, tn, qtn))
        return out

    rowsA = rows_for("01001001", sA)
    rowsB = rows_for("01001001", sB)
    # Qualitätscode 2 ("douteuse") und fehlende Koordinaten werden verworfen
    bad_day = date(1985, 7, 10)
    rowsA = [(n, la, lo, d, tx, "2" if d == bad_day else q1, tn, qn) for n, la, lo, d, tx, q1, tn, qn in rowsA]
    rowsA.append(("01001001", "", "", date(1980, 1, 1), 999, "0", 999, "0"))        # ohne Koordinaten
    rowsB += rows_for("99999002", {date(2000, 1, 1): (100, 50), date(2001, 6, 6): (300, 150)})
    gzA, gzB = make_mf_gz(rowsA), make_mf_gz(rowsB)

    unA = core.parse_mf_stream(io.BytesIO(gzA), cutoff_year=2025)
    unB = core.parse_mf_stream(io.BytesIO(gzB), cutoff_year=2025)
    src.install_core_hooks()
    try:
        hA = core.parse_mf_stream(io.BytesIO(gzA), cutoff_year=2025)
        hB = core.parse_mf_stream(io.BytesIO(gzB), cutoff_year=2025)
        for h, u in ((hA, unA), (hB, unB)):
            assert strip_pk(h[0]) == u[0] and h[1] == u[1] and h[2] == u[2]
        expectedA = only_present(sA)
        expectedA[bad_day] = (None, expectedA[bad_day][1])                       # nur Tmax war als zweifelhaft markiert
        assert series_dict(hA[0]["MF:01001001"]["_pk"]) == {d: v for d, v in expectedA.items() if v != (None, None)}
        # zwei Ressourcen (Perioden) zusammenführen -> wie ein Gesamtlauf; Cache-Roundtrip (Pickle) dazwischen
        hA_cached = pickle.loads(pickle.dumps(hA, protocol=pickle.HIGHEST_PROTOCOL))
        merged: dict = {}
        core.merge_mf_partial(merged, hA_cached[0])
        core.merge_mf_partial(merged, hB[0])
        final_states = core.finalize_mf_states(merged)
        st = final_states["MF:01001001"]
        ser = st["_pk"]
        expected_full = {**expectedA, **only_present(upto(sB))}
        expected_full = {d: v for d, v in expected_full.items() if v != (None, None)}
        assert series_dict(ser) == expected_full
        check_engine_vs_core_state(ser.to_final(), strip_pk(st))
        # Mutation der zusammengeführten Reihe darf die zwischengespeicherten Teilstände nicht verändern
        ser.add(2020, 1, 1, 1, 1)
        assert series_dict(hB[0]["MF:01001001"]["_pk"]).get(date(2020, 1, 1)) != (1, 1)
        # laufendes Jahr: unverändert und ohne Reihe
        cu = core.parse_mf_stream(io.BytesIO(gzB), exact_year=2025)
        assert all("_pk" not in v for v in cu[0].values()) and cu[1]
        # Ressourcen-Cache (Einzeldatei-Shard) enthält die Reihe, und ein erneuter Lauf nutzt sie
        with tempfile.TemporaryDirectory() as tmp:
            res = {"url": "https://example.invalid/Q_01_previous-1950-1989_RR-T-Vent.csv.gz", "dept": "01", "period": (1950, 1989)}
            real_open = core.http_open
            core.http_open = lambda url, attempts=1, timeout=1: io.BytesIO(gzA)
            try:
                p1, m1, mode1, _ = core.process_mf_historical_resource(res, 2025, Path(tmp), False)
                core.http_open = lambda *a, **k: (_ for _ in ()).throw(AssertionError("zweiter Lauf darf nicht laden"))
                p2, m2, mode2, _ = core.process_mf_historical_resource(res, 2025, Path(tmp), False)
            finally:
                core.http_open = real_open
            assert (mode1, mode2) == ("download", "cache")
            assert series_dict(p2["MF:01001001"]["_pk"]) == series_dict(p1["MF:01001001"]["_pk"])
    finally:
        src.uninstall_hooks()
    passed("Météo-France: QC wie im Core, Zusammenführen mehrerer Perioden, Einzeldatei-Cache enthält Reihen")


# =========================================================================== Österreich, Polen
def test_austria() -> None:
    if not have("update_geosphere_austria_station_cache"):
        return skipped("GeoSphere Austria", "Modul fehlt")
    at = importlib.import_module("update_geosphere_austria_station_cache")
    s1 = synth(1990, 2025, 31, gap=0.03)
    s2 = synth(1990, 2025, 32)

    def payload(series_by_station: dict, y0: int, y1: int) -> dict:
        days = [date(y0, 1, 1) + dt.timedelta(days=i) for i in range((date(y1, 12, 31) - date(y0, 1, 1)).days + 1)]
        feats = []
        for station, series in series_by_station.items():
            tx = [None if series.get(d, (None, None))[0] is None else series[d][0] / 10 for d in days]
            tn = [None if series.get(d, (None, None))[1] is None else series[d][1] / 10 for d in days]
            tx[5] = -99.0                                  # Ausreißer außerhalb der Adaptergrenzen -> verworfen
            feats.append({"properties": {"station": station, "parameters": {"tlmax": {"data": tx}, "tlmin": {"data": tn}}}})
        return {"timestamps": [f"{d.isoformat()}T00:00+00:00" for d in days], "features": feats}

    p_old = payload({1: s1, 2: s2}, 1990, 2007)
    s1 = {**s1, **synth(2026, 2026, 33)}                              # 2026 liegt hinter dem Cutoff 2025
    s2 = {**s2, **synth(2026, 2026, 34)}
    p_new = payload({1: s1, 2: s2}, 2008, 2026)
    un_old = at.parse_feature_collection(p_old, "tlmax", "tlmin", cutoff_year=2025)
    un_new = at.parse_feature_collection(p_new, "tlmax", "tlmin", cutoff_year=2025)
    src.install_austria_hooks(at)
    try:
        h_old = at.parse_feature_collection(p_old, "tlmax", "tlmin", cutoff_year=2025)
        h_new = at.parse_feature_collection(p_new, "tlmax", "tlmin", cutoff_year=2025)
        assert strip_pk(h_old[0]) == un_old[0] and h_old[1] == un_old[1]
        # Blockcache-Roundtrip, dann zusammenführen und finalisieren wie build_baseline
        cached = pickle.loads(pickle.dumps({"partial": h_old[0]}, protocol=pickle.HIGHEST_PROTOCOL))
        merged: dict = {}
        at.merge_partial_states(merged, cached["partial"])
        at.merge_partial_states(merged, h_new[0])
        states = at.finalize_partial_states(merged)
        expected = {}
        for d, (tx, tn) in only_present(upto(s1)).items():
            expected[d] = (tx, tn)
        assert max(d.year for d in expected) == 2025
        got = series_dict(states["GSA:1"]["_pk"])
        # Der Ausreißer -99 °C steht in jedem Block an Position 5 (6.1.1990 und 6.1.2008): Der Adapter verwirft ihn
        # (Grenzwert in temp_to_tenths), also fehlt dort Tmax.
        for d in (date(1990, 1, 6), date(2008, 1, 6)):
            if d in expected:
                expected[d] = (None, expected[d][1])
        expected = {d: v for d, v in expected.items() if v != (None, None)}
        assert got == expected
        final = states["GSA:1"]["_pk"].to_final()
        base_state = at.finalize_partial_states(merge_unhooked(at, un_old[0], un_new[0]))["GSA:1"]
        check_engine_vs_core_state(final, base_state)
        assert strip_pk(states) == {k: v for k, v in at.finalize_partial_states(merge_unhooked(at, un_old[0], un_new[0])).items()}
        # laufendes Jahr: unverändert
        cu = at.parse_feature_collection(p_new, "tlmax", "tlmin", exact_year=2026)
        assert cu[0] == {} and cu[1]
    finally:
        src.uninstall_hooks()
    passed("Österreich: Hook ändert nichts, Blockcache + Merge + Finalize behalten die Reihen")


def merge_unhooked(mod, *partials) -> dict:
    """Merge ohne Hook (nutzt die Originalfunktion, solange die Hooks installiert sind)."""
    target: dict = {}
    original = src._orig(mod, "merge_partial_states") if (mod.__name__, "merge_partial_states") in src._ORIG else mod.merge_partial_states
    for p in partials:
        original(target, p)
    return target


def make_imgw_zip(rows: list, member: str) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    for row in rows:
        w.writerow(row)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(member, buf.getvalue().encode("cp1250", errors="replace"))
        zf.writestr("k_d_t_01_2001.csv", "ignored;reduced\n")
    return out.getvalue()


def test_poland() -> None:
    if not have("update_imgw_poland_station_cache"):
        return skipped("IMGW Polen", "Modul fehlt")
    pl = importlib.import_module("update_imgw_poland_station_cache")
    schema = {"headers": ["NSP", "POST", "ROK", "MC", "DZ", "TMAX", "WTMAX", "TMIN", "WTMIN"],
              "station": 0, "name": 1, "year": 2, "month": 3, "day": 4, "tmax": 5, "tmin": 7}
    s1 = synth(1951, 2000, 41)
    s2 = synth(2001, 2026, 42)                                      # 2026 liegt hinter dem Cutoff 2025

    def rows(series: dict, code: str, name: str):
        out = []
        for d, (tx, tn) in sorted(series.items()):
            f = lambda v: "" if v is None else f"{v / 10:.1f}".replace(".", ",")
            out.append([code, name, d.year, d.month, d.day, f(tx), "", f(tn), ""])
        return out

    old_rows = rows(s1, "250180010", "Łódź") + rows({date(1999, 5, 5): (1000, 900)}, "250180010", "Łódź")  # 100 °C: außerhalb der Adaptergrenze
    zip_old = make_imgw_zip(old_rows, "k_d_01_1951-2000.csv")
    zip_new = make_imgw_zip(rows(s2, "250180010", "Łódź"), "k_d_01_2001-2025.csv")
    un_old = pl.parse_zip(zip_old, schema, cutoff_year=2025)
    un_new = pl.parse_zip(zip_new, schema, cutoff_year=2025)
    src.install_poland_hooks(pl)
    try:
        h_old = pl.parse_zip(zip_old, schema, cutoff_year=2025)
        h_new = pl.parse_zip(zip_new, schema, cutoff_year=2025)
        assert strip_pk(h_old[0]) == un_old[0] and h_old[1] == un_old[1] and h_old[2] == un_old[2]
        sid = "IMGW:250180010"
        expected = only_present(s1)
        assert series_dict(h_old[0][sid]["_pk"]) == expected              # 100 °C wurde vom Adapter verworfen
        merged: dict = {}
        pl.merge_partial(merged, pickle.loads(pickle.dumps(h_old[0])))
        pl.merge_partial(merged, h_new[0])
        states = pl.finalize_partial_states(merged)
        full = {**only_present(s1), **only_present(upto(s2))}
        assert series_dict(states[sid]["_pk"]) == full
        ref = pl.finalize_partial_states(merge_unhooked(pl, un_old[0], un_new[0]))
        check_engine_vs_core_state(states[sid]["_pk"].to_final(), ref[sid])
        check_engine_against_series(states[sid]["_pk"].to_final(), full, step=11)
        assert strip_pk(states) == ref
        # laufendes Jahr: unverändert, keine Erfassung nötig
        cu = pl.parse_zip(zip_new, schema, exact_year=2026)
        assert cu[0] == {} and cu[1]
        # Shard-Cache: erster Lauf lädt, zweiter liest aus dem Cache und liefert die Reihe weiter
        with tempfile.TemporaryDirectory() as tmp:
            real = pl.read_bytes
            pl.read_bytes = lambda url, attempts=3, timeout=120: zip_new
            try:
                resource = {"key": "2001_2025", "url": "https://example.invalid/2001.zip"}
                p1, m1, e1 = pl.process_resource(resource, schema, Path(tmp), 2025)
                pl.read_bytes = lambda *a, **k: (_ for _ in ()).throw(AssertionError("zweiter Lauf darf nicht laden"))
                p2, m2, e2 = pl.process_resource(resource, schema, Path(tmp), 2025)
            finally:
                pl.read_bytes = real
            assert (m1, m2, e1, e2) == ("download", "cache", None, None)
            assert series_dict(p2["partial"][sid]["_pk"]) == only_present(upto(s2))
        # Thread-Sicherheit: parallele Aufrufe vermischen die erfassten Bytes nicht
        from concurrent.futures import ThreadPoolExecutor
        zips = [zip_old, zip_new] * 6
        with ThreadPoolExecutor(max_workers=6) as pool:
            outs = list(pool.map(lambda z: pl.parse_zip(z, schema, cutoff_year=2025), zips))
        for z, o in zip(zips, outs):
            want = only_present(s1 if z is zip_old else upto(s2))
            assert series_dict(o[0][sid]["_pk"]) == want
    finally:
        src.uninstall_hooks()
    passed("IMGW Polen: Hook ändert nichts, Shard-Cache + Merge + Threads sicher")


# =========================================================================== Spanien, Niederlande, Belgien, Schweiz, Tschechien
def allsrc_or_none():
    if not have("update_europe_station_records_all_sources"):
        return None
    return importlib.import_module("update_europe_station_records_all_sources")


def test_aemet() -> None:
    if not have("update_aemet_spain_station_cache"):
        return skipped("AEMET Spanien", "Modul fehlt")
    am = importlib.import_module("update_aemet_spain_station_cache")
    allsrc = allsrc_or_none()
    s1 = synth(2001, 2025, 51)
    s2 = synth(2001, 2025, 52)

    def rows(series: dict, sid: str, lo: date, hi: date):
        out = []
        for d, (tx, tn) in sorted(series.items()):
            if lo <= d <= hi:
                f = lambda v: None if v is None else f"{v / 10:.1f}".replace(".", ",")
                out.append({"indicativo": sid, "fecha": d.isoformat(), "nombre": f"EST {sid}", "tmax": f(tx), "tmin": f(tn)})
        return out

    inv = {"A": {"id": "A"}}
    w1 = (date(2001, 1, 1), date(2013, 12, 31))
    w2 = (date(2014, 1, 1), date(2025, 12, 31))
    pay1 = rows(s1, "A", *w1) + rows(s2, "B", *w1)
    pay2 = rows(s1, "A", *w2) + rows(s2, "B", *w2)
    rec_u: dict = {}
    am.consume_daily_payload(pay1, window_start=w1[0], window_end=w1[1], inventory={}, records=rec_u)
    am.consume_daily_payload(pay2, window_start=w2[0], window_end=w2[1], inventory={}, records=rec_u)
    src.install_aemet_hooks(am)
    try:
        rec_h: dict = {}
        inv_h: dict = {}
        am.consume_daily_payload(pay1, window_start=w1[0], window_end=w1[1], inventory=inv_h, records=rec_h)
        am.consume_daily_payload(pay1, window_start=w1[0], window_end=w1[1], inventory=inv_h, records=rec_h)   # Fenster erneut (Wiederholung nach Abbruch)
        am.consume_daily_payload(pay2, window_start=w2[0], window_end=w2[1], inventory=inv_h, records=rec_h)
        for sid in ("A", "B"):
            h = strip_pk(rec_h[sid])
            u = rec_u[sid]
            for key in ("first_date", "last_date", "tmax_abs", "tmax_low_abs", "tmin_abs", "tmin_high_abs", "calendar_tmax", "calendar_tmin"):
                assert h[key] == u[key], (sid, key)               # Rekorde unverändert; nur observation_days zählt die Wiederholung doppelt (Adapter-Eigenheit)
        assert series_dict(rec_h["A"]["_pk"]) == only_present(s1) and series_dict(rec_h["B"]["_pk"]) == only_present(s2)
        final = rec_h["A"]["_pk"].to_final()
        check_engine_vs_compact(final, rec_u["A"], lambda v: int(round(float(v) * 10.0)))
        check_engine_against_series(final, s1, step=13)
        # Adapter-Fehler (außerhalb des Fensters / unplausibel) bleiben Fehler und erfassen nichts
        bad = [{"indicativo": "Z", "fecha": "2020-01-01", "tmax": "99,0", "tmin": "1,0"}]
        try:
            am.consume_daily_payload(bad, window_start=date(2020, 1, 1), window_end=date(2020, 1, 14), inventory={}, records=(rz := {}))
            raise AssertionError("unplausibler Wert muss den Adapter-Fehler auslösen")
        except RuntimeError:
            assert "Z" not in rz or "_pk" not in rz["Z"]
        # Einseitige Werte: nur Tmax -> Reihe hat nur Tmax
        only = [{"indicativo": "C", "fecha": "2020-07-01", "tmax": "30,5", "tmin": ""}]
        rc: dict = {}
        am.consume_daily_payload(only, window_start=date(2020, 7, 1), window_end=date(2020, 7, 14), inventory={}, records=rc)
        assert list(rc["C"]["_pk"].items()) == [(2020, 7, 1, 305, None)]
    finally:
        src.uninstall_hooks()

    # ---- Fortsetzung nach Abbruch: build_baseline unterbrechen, neu starten, mit durchgehendem Lauf vergleichen
    real_fetch, real_start = am.fetch_api_payload, am.START_DATE
    am.START_DATE = date(2001, 1, 1)
    calls = {"n": 0, "fail_after": None}
    inventory_payload = [{"indicativo": f"I{i:03d}", "nombre": f"X{i}", "provincia": "P", "altitud": "10", "latitud": "402441N",
                          "longitud": "0034040W", "indsinop": ""} for i in range(120)]

    def fake_fetch(api_path, api_key, *, label, no_data_is_empty=False):
        if api_path == am.INVENTORY_PATH:
            return inventory_payload
        calls["n"] += 1
        if calls["fail_after"] is not None and calls["n"] > calls["fail_after"]:
            raise RuntimeError("simulierter Netzabbruch")
        lo, hi = (date.fromisoformat(x) for x in re.findall(r"\d{4}-\d{2}-\d{2}", api_path)[:2])
        return rows(s1, "A", lo, hi) + rows(s2, "B", lo, hi)

    am.fetch_api_payload = fake_fetch
    src.install_aemet_hooks(am)
    try:
        with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
            full = am.build_baseline(api_key="x", cutoff_year=2025, cache_dir=Path(t1))
            assert full["complete"]
            calls.update(n=0, fail_after=120)
            try:
                am.build_baseline(api_key="x", cutoff_year=2025, cache_dir=Path(t2))
                raise AssertionError("Abbruch erwartet")
            except RuntimeError as exc:
                assert "simulierter" in str(exc)
            # frischer Prozess: Hooks neu installieren, Fortschritt von der Platte lesen
            src.uninstall_hooks()
            src.install_aemet_hooks(am)
            calls.update(n=0, fail_after=None)
            resumed = am.build_baseline(api_key="x", cutoff_year=2025, cache_dir=Path(t2))
            assert resumed["complete"] and calls["n"] > 0
            base_full = am.load_baseline(Path(t1), 2025)
            base_res = am.load_baseline(Path(t2), 2025)
            for sid, ref_series in (("A", s1), ("B", s2)):
                a = series_dict(base_full["records"][sid]["_pk"])
                b = series_dict(base_res["records"][sid]["_pk"])
                assert a == b == only_present(ref_series), sid
            engines = src._engines_from_holders("AEMET", base_res["records"], lambda raw: f"AEMET:{raw}")
            check_engine_against_series(engines["AEMET:A"], s1, step=17)
            # Cache ohne Hook gebaut -> klare Fehlermeldung statt leerer Karte
            try:
                src._engines_from_holders("AEMET", {k: strip_pk(v) for k, v in base_res["records"].items()}, lambda raw: raw)
                raise AssertionError("fehlende Reihen müssen auffallen")
            except RuntimeError as exc:
                assert "force-baseline" in str(exc)
    finally:
        src.uninstall_hooks()
        am.fetch_api_payload, am.START_DATE = real_fetch, real_start
    passed("AEMET Spanien: Hook ändert nichts, Wiederholung idempotent, Abbruch + Fortsetzung = durchgehender Lauf")


def knmi_text(series_by_station: dict, lo: date, hi: date) -> str:
    lines = ["# SOURCE: KNMI", "#", "# STN      LON(east)   LAT(north)     ALT(m)  NAME"]
    for i, stn in enumerate(sorted(series_by_station)):
        lines.append(f"# {stn}:         {5.0 + i:.3f}       {52.0 + i / 10:.3f}       2.00  STATION {stn}")
    lines += ["#", "# STN,YYYYMMDD,   TN,   TX", "#"]
    for stn in sorted(series_by_station):
        for d, (tx, tn) in sorted(series_by_station[stn].items()):
            if lo <= d <= hi and (tx is not None or tn is not None):
                lines.append(f"  {stn},{d:%Y%m%d},{'' if tn is None else tn:>5},{'' if tx is None else tx:>5}")
    return "\n".join(lines) + "\n"


def test_knmi() -> None:
    if not have("update_knmi_netherlands_station_cache"):
        return skipped("KNMI Niederlande", "Modul fehlt")
    kn = importlib.import_module("update_knmi_netherlands_station_cache")
    s260 = synth(1986, 2025, 61)
    s280 = synth(1986, 2025, 62)
    both = {"260": s260, "280": s280}
    rows = kn.parse_daily_rows(knmi_text(both, date(1986, 1, 1), date(2025, 12, 31)))
    rec_u: dict = {}
    kn.consume_rows(rec_u, rows)
    src.install_knmi_hooks(kn)
    try:
        rec_h: dict = {}
        kn.consume_rows(rec_h, rows)
        for sid in ("260", "280"):
            assert strip_pk(rec_h[sid]) == rec_u[sid], sid
        assert series_dict(rec_h["260"]["_pk"]) == only_present(s260)
        final = rec_h["260"]["_pk"].to_final()
        check_engine_vs_compact(final, rec_u["260"], lambda v: int(round(float(v) * 10.0)))
        check_engine_against_series(final, s260, step=19)
    finally:
        src.uninstall_hooks()

    # ---- Fortsetzung nach Abbruch (Jahres-Checkpoints) und Laufzeitgrenze
    real_req, real_start = kn.request_knmi, kn.START_YEAR
    kn.START_YEAR = 1986
    state = {"n": 0, "fail_after": None}

    def fake_request(start: date, end: date) -> str:
        state["n"] += 1
        if state["fail_after"] is not None and state["n"] > state["fail_after"]:
            raise RuntimeError("simulierter Netzabbruch")
        return knmi_text(both, start, end)

    kn.request_knmi = fake_request
    src.install_knmi_hooks(kn)
    try:
        with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2, tempfile.TemporaryDirectory() as t3:
            p_full = kn.build_baseline(Path(t1), 2025)
            assert kn.valid_final_baseline(p_full, 2025)
            state.update(n=0, fail_after=15)
            try:
                kn.build_baseline(Path(t2), 2025)
                raise AssertionError("Abbruch erwartet")
            except RuntimeError as exc:
                assert "simulierter" in str(exc)
            src.uninstall_hooks()
            src.install_knmi_hooks(kn)                                  # frischer Prozess
            state.update(n=0, fail_after=None)
            p_res = kn.build_baseline(Path(t2), 2025)
            assert kn.valid_final_baseline(p_res, 2025) and state["n"] == 40 - 15
            a, b = kn.load_pickle_gzip(p_full), kn.load_pickle_gzip(p_res)
            for stn, ref in (("260", s260), ("280", s280)):
                assert series_dict(a["records"][stn]["_pk"]) == series_dict(b["records"][stn]["_pk"]) == only_present(ref)
            # Laufzeitgrenze 0: Zwischenstand, keine fertige Baseline
            state.update(n=0, fail_after=None)
            p_part = kn.build_baseline(Path(t3), 2025, max_runtime_minutes=0.0)
            assert not kn.valid_final_baseline(p_part, 2025)
    finally:
        src.uninstall_hooks()
        kn.request_knmi, kn.START_YEAR = real_req, real_start
    passed("KNMI Niederlande: Hook ändert nichts, Abbruch + Fortsetzung = durchgehender Lauf")


def test_belgium() -> None:
    if not have("update_rmi_belgium_station_cache"):
        return skipped("KMI/RMI Belgien", "Modul fehlt")
    be = importlib.import_module("update_rmi_belgium_station_cache")
    allsrc = allsrc_or_none()
    uccle = be.UCCLE_CODE
    su = synth(1950, 2025, 71)
    so = synth(1952, 2025, 72)
    # Zwei Dezimalstellen wie bei den AWS-Daten; 14,25 prüft die Rundung gegen den Adapter-Pfad (round(x, 2) -> Zehntel)
    def val(v):
        return None if v is None else (v / 10 + 0.05 if v % 7 == 0 else v / 10)

    def feed(records: dict) -> None:
        for sid, series in ((uccle, su), ("6455", so)):
            for d, (tx, tn) in sorted(series.items()):
                prov = "GHCN_UCCLE" if (sid == uccle and d.year < 2000) else ("RMI_SYNOP" if d.year < 2000 else "RMI_AWS")
                be.consume_day(records, sid, d, val(tn), val(tx), prov)

    rec_u: dict = {}
    feed(rec_u)
    src.install_belgium_hooks(be)
    try:
        rec_h: dict = {}
        feed(rec_h)
        for sid in (uccle, "6455"):
            assert strip_pk(rec_h[sid]) == rec_u[sid], sid
        ser_u = rec_h[uccle]["_pk"]
        assert ser_u.day_count() == len(only_present(su))
        if allsrc is not None:
            states = allsrc.compact_records_to_core_states(rec_u, prefix="RMI")
            for sid, series in ((uccle, su), ("6455", so)):
                check_engine_vs_core_state(rec_h[sid]["_pk"].to_final(), states[f"RMI:{sid}"], compare_dates=False)
        # Rundung: derselbe Wert wie über den bestehenden kompakten Pfad (round(x, 2) -> int(round(x * 10)))
        for d, (tx, tn) in list(su.items())[:4000]:
            if tx is not None and val(tx) is not None:
                expected = int(round(round(float(val(tx)), 2) * 10.0))
                got = ser_u.y[d.year][E._POS_TABLE[d.month * 32 + d.day]]
                if d.year >= 1950 and got != E.MISSING:
                    assert got == expected, (d, got, expected)
        # Uccle: alle Jahre in den Klimamitteln; andere Station: nur AWS ab 2000
        engines = src._engines_from_holders("KMI/RMI", rec_h, lambda raw: f"RMI:{raw}",
                                            normals_from=lambda raw: None if raw == uccle else src.BELGIUM_NORMALS_FROM_YEAR)
        e_uc, e_ot = engines[f"RMI:{uccle}"], engines["RMI:6455"]
        ri_6190 = E.REF_KEYS.index("1961_1990")
        ri_9120 = E.DEFAULT_REF_INDEX
        assert any(E.normal_hundredths(e_uc["TMAX"], ri_6190, p) is not None for p in range(366))        # Uccle: 1961-1990 vorhanden
        assert all(E.normal_hundredths(e_ot["TMAX"], ri_6190, p) is None for p in range(366))            # SYNOP-Zeitraum zählt nicht
        assert any(E.normal_hundredths(e_ot["TMAX"], ri_9120, p) is not None for p in range(366))        # 2000-2020 = 21 Jahre
        # Rekorde und Messjahre der anderen Station nutzen alle Jahre (wie der bestehende Rekordstand)
        assert E.observed_years_at(e_ot["TMAX"], E.POS["07-01"]) == sum(1 for d, v in so.items() if (d.month, d.day) == (7, 1) and v[0] is not None)
    finally:
        src.uninstall_hooks()
    passed("KMI/RMI Belgien: Hook ändert nichts, Rundung wie Adapter, SYNOP-Zeit nur für Rekorde")


def test_meteoswiss() -> None:
    if not have("update_meteoswiss_switzerland_station_cache"):
        return skipped("MeteoSwiss Schweiz", "Modul fehlt")
    sw = importlib.import_module("update_meteoswiss_switzerland_station_cache")
    series = synth(1980, 2025, 81)
    raw_lines = ["station_abbr;reference_timestamp;tre200dn;tre200dx"]
    for d, (tx, tn) in sorted(series.items()):
        raw_lines.append(f"BER;{d:%d.%m.%Y} 00:00;{'' if tn is None else f'{tn / 10:.1f}'};{'' if tx is None else f'{tx / 10:.1f}'}")
    raw = ("\n".join(raw_lines) + "\n").encode("utf-8")
    rows = sw.parse_daily_asset(raw, cutoff_year=2025, historical_qc=True, qc_stats={})
    assert rows
    rec_u = sw.empty_record()
    for d, tn, tx in rows:
        sw.consume_day(rec_u, d, tn, tx)
    src.install_swiss_hooks(sw)
    try:
        rec_h = sw.empty_record()
        for d, tn, tx in rows:
            sw.consume_day(rec_h, d, tn, tx)
        assert strip_pk(rec_h) == rec_u
        got = series_dict(rec_h["_pk"])
        expect = {d: (None if tx is None else int(round(tx * 10.0)), None if tn is None else int(round(tn * 10.0))) for d, tn, tx in rows}
        assert got == expect
        final = rec_h["_pk"].to_final()
        check_engine_vs_compact(final, rec_u, lambda v: int(round(float(v) * 10.0)))
        # Rückgabewert False (kein Wert) -> keine Reihe
        empty = sw.empty_record()
        assert sw.consume_day(empty, date(2020, 1, 1), None, None) is False and "_pk" not in empty
    finally:
        src.uninstall_hooks()
    passed("MeteoSwiss Schweiz: Hook ändert nichts, Reihe + Rekorde stimmen")


# =========================================================================== Stufe B2.2: Dänemark, Schweden, Norwegen, Finnland
def test_dmi() -> None:
    if not have("update_dmi_denmark_station_cache"):
        return skipped("DMI Dänemark", "Modul fehlt")
    dm = importlib.import_module("update_dmi_denmark_station_cache")
    sid = "30380"
    series = synth(1951, 2025, 91)
    book_years = {y for y in range(1951, 1984) if y not in dm.MISSING_YEARBOOK_YEARS}
    # Jahrbuch-CSV (1951-1983 ohne die offiziell fehlenden Jahrbuchjahre)
    lines = ["#StatID,yyyy,mm,dd,tmax,tmin,StNavn"]
    for d, (tx, tn) in sorted(series.items()):
        if d.year in book_years:
            lines.append(f"{sid},{d.year},{d.month},{d.day},{'' if tx is None else tx / 10},{'' if tn is None else tn / 10},Kobenhavn")
    book_rows, names = dm.parse_yearbook_csv(("\n".join(lines) + "\n").encode("utf-8"))
    assert names[sid] == "Kobenhavn" and book_rows
    # GHCN-Brücke: ganze Reihe als .dly, der Adapter nimmt nur seine Brückenjahre; einige Werte tragen ein Qualitätsflag
    both = [d for d, (tx, tn) in sorted(series.items()) if tx is not None and tn is not None and dm.wanted_bridge_year(d.year)]
    flagged = {("TMAX", d.year, d.month, d.day) for d in both[::97]} | {("TMIN", d.year, d.month, d.day) for d in both[5::89]}
    bridge_rows = dm.parse_ghcn_dly(make_dly(series, "DAM00030380", flagged).decode("ascii"), station_id=sid)
    assert bridge_rows
    # climateData ab 2011 (Zeilen wie climate_year_rows sie liefert)
    climate_rows = [(sid, d, None if tn is None else tn / 10.0, None if tx is None else tx / 10.0)
                    for d, (tx, tn) in sorted(series.items()) if d.year >= dm.CLIMATE_FIRST_YEAR]

    def feed(records: dict) -> None:
        for row_sid, d, tn, tx in book_rows:
            dm.consume_row(records, row_sid, d, tn, tx, provenance="DMI_YEARBOOK")
        for row_sid, d, tn, tx in bridge_rows:
            dm.consume_row(records, row_sid, d, tn, tx, provenance="GHCN_BRIDGE")
        for row_sid, d, tn, tx in climate_rows:
            dm.consume_row(records, row_sid, d, tn, tx, provenance="DMI_CLIMATE")

    rec_u: dict = {}
    feed(rec_u)
    src.install_dmi_hooks(dm)
    try:
        rec_h: dict = {}
        feed(rec_h)
        assert strip_pk(rec_h[sid]) == rec_u[sid]
        expect = {}
        for d, (tx, tn) in series.items():
            if dm.wanted_bridge_year(d.year) and d.year not in book_years:
                if ("TMAX", d.year, d.month, d.day) in flagged:
                    tx = None
                if ("TMIN", d.year, d.month, d.day) in flagged:
                    tn = None
            if tx is not None or tn is not None:
                expect[d] = (tx, tn)
        assert series_dict(rec_h[sid]["_pk"]) == expect
        check_engine_vs_compact(rec_h[sid]["_pk"].to_final(), rec_u[sid])
        # ein Tag ohne Wert erzeugt keine Reihe
        empty: dict = {}
        assert dm.consume_row(empty, "30381", date(2020, 1, 1), None, None, provenance="X") is False and empty == {}
    finally:
        src.uninstall_hooks()
    passed("DMI Dänemark: Hook ändert nichts, Jahrbuch + GHCN-Brücke (Flags) + climateData ergeben eine lückenlose Reihe")


def test_smhi() -> None:
    if not have("update_smhi_sweden_station_cache"):
        return skipped("SMHI Schweden", "Modul fehlt")
    sm = importlib.import_module("update_smhi_sweden_station_cache")
    series = synth(1961, 2025, 93)
    unchecked = lambda d: d.toordinal() % 11 == 0                                  # an diesen Tagen nur Qualität Y (ungeprüft)

    def csv_for(index: int) -> bytes:
        out = ["Stationsnamn;Test", "", "Datum;Tid (UTC);Lufttemperatur;Kvalitet"]
        for d, v in sorted(series.items()):
            if v[index] is not None:
                out.append(f"{d.isoformat()};06:00:00;{v[index] / 10:.1f};{'Y' if unchecked(d) else 'G'}")
        return ("\n".join(out) + "\n").encode("utf-8")

    tn_rows = sm.parse_corrected_archive(csv_for(1), cutoff_year=2025)
    tx_rows = sm.parse_corrected_archive(csv_for(0), cutoff_year=2025)
    assert tn_rows and tx_rows
    merged, qcounts = sm.merge_station_archives(tn_rows, tx_rows, accepted_quality=sm.ACCEPTED_HISTORICAL_QUALITY)
    assert qcounts.get("Y") and qcounts.get("G")

    def feed(records: dict) -> None:
        for d, tn, tx in merged:
            sm.consume_day(records, "97400", d, tn, tx)

    rec_u: dict = {}
    feed(rec_u)
    src.install_smhi_hooks(sm)
    try:
        rec_h: dict = {}
        feed(rec_h)
        assert strip_pk(rec_h["97400"]) == rec_u["97400"]
        expect = {d: v for d, v in series.items() if not unchecked(d) and (v[0] is not None or v[1] is not None)}
        assert series_dict(rec_h["97400"]["_pk"]) == expect                         # ungeprüfte Tage fehlen auch in der Reihe
        check_engine_vs_compact(rec_h["97400"]["_pk"].to_final(), rec_u["97400"])
    finally:
        src.uninstall_hooks()
    passed("SMHI Schweden: Hook ändert nichts, nur Qualität G fließt in die Reihe")


def test_frost() -> None:
    if not have("update_frost_norway_station_cache"):
        return skipped("Frost Norwegen", "Modul fehlt")
    fr = importlib.import_module("update_frost_norway_station_cache")
    stations = {"SN18700": synth(1961, 2025, 94), "SN18701": synth(1975, 2025, 95)}

    def api_rows(year: int, noise: float = 0.04) -> list:
        rows = []
        for sid, series in stations.items():
            for d, (tx, tn) in sorted(series.items()):
                if d.year != year:
                    continue
                obs = []
                for element, v in ((fr.TMAX, tx), (fr.TMIN, tn)):
                    if v is None:
                        continue
                    value = v / 10.0 + (noise if v % 3 == 0 else 0.0)                 # zwei Dezimalstellen: Rundung wie im Adapter
                    obs.append({"elementId": element, "timeResolution": "P1D", "value": value, "qualityCode": 0})
                    obs.append({"elementId": element, "timeResolution": "P1D", "value": value + 7.0, "qualityCode": 4})   # schlechter, verliert
                rows.append({"sourceId": f"{sid}:0", "referenceTime": f"{d.isoformat()}T00:00:00.000Z", "observations": obs})
        return rows

    day_rows = {y: fr.flatten_best_observations(api_rows(y), date(y, 1, 1), date(y + 1, 1, 1)) for y in range(1961, 2026)}

    def feed(records: dict) -> None:
        for y in sorted(day_rows):
            fr.consume_rows(records, day_rows[y])

    rec_u: dict = {}
    feed(rec_u)
    src.install_frost_hooks(fr)
    try:
        rec_h: dict = {}
        feed(rec_h)
        for sid, series in stations.items():
            assert strip_pk(rec_h[sid]) == rec_u[sid], sid
            tenths = lambda v: None if v is None else int(round(round(v / 10.0 + (0.04 if v % 3 == 0 else 0.0), 1) * 10.0))
            expect = {d: (tenths(tx), tenths(tn)) for d, (tx, tn) in series.items() if tx is not None or tn is not None}
            assert series_dict(rec_h[sid]["_pk"]) == expect, sid
            check_engine_vs_compact(rec_h[sid]["_pk"].to_final(), rec_u[sid], compare_dates=False)
        # Werte wie die echte API (eine Dezimalstelle): Rekorde stimmen auch im Datum exakt
        clean = {y: fr.flatten_best_observations(api_rows(y, 0.0), date(y, 1, 1), date(y + 1, 1, 1)) for y in range(1961, 2026)}
        rec_c: dict = {}
        for y in sorted(clean):
            fr.consume_rows(rec_c, clean[y])
        for sid in stations:
            check_engine_vs_compact(rec_c[sid]["_pk"].to_final(), rec_c[sid])
        assert fr.consume_rows({}, [("SN1", date(2020, 1, 1), None, None)]) == 0
    finally:
        src.uninstall_hooks()
    passed("Frost Norwegen: Hook ändert nichts, bessere Qualität gewinnt, Rundung wie Adapter")


def fmi_xml(stations: dict, days: list) -> bytes:
    """stations: {fmisid: {date: (tx, tn)}} (Zehntelgrad); alle Stationen mit denselben Tagen (rechteckiges Coverage)."""
    loc, pts, positions, values = [], [], [], []
    for i, (fid, series) in enumerate(sorted(stations.items())):
        lat, lon = 60.0 + i, 24.0 + i
        loc.append(f'<Location><gml:identifier codeSpace="http://xml.fmi.fi/namespace/stationcode/fmisid">{fid}</gml:identifier>'
                   f'<gml:name codeSpace="http://xml.fmi.fi/namespace/locationcode/name">Station {fid}</gml:name>'
                   f'<representativePoint xlink:href="#p{i}"/></Location>')
        pts.append(f'<gml:pointMember><gml:Point gml:id="p{i}"><gml:pos>{lat} {lon}</gml:pos></gml:Point></gml:pointMember>')
        for d in days:
            epoch = int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp())
            positions.append(f"{lat} {lon} {epoch}")
            tx, tn = series.get(d, (None, None))
            fmt = lambda v: "NaN" if v is None else f"{v / 10:.1f}"
            values.append(f"{fmt(tn)} {fmt(tx)}")
    return ('<?xml version="1.0"?><root xmlns:gml="http://www.opengis.net/gml/3.2" xmlns:swe="http://www.opengis.net/swe/2.0" '
            'xmlns:xlink="http://www.w3.org/1999/xlink">' + "".join(loc) + "".join(pts)
            + '<swe:DataRecord><swe:field name="tmin"/><swe:field name="tmax"/></swe:DataRecord>'
            + "<positions>" + " ".join(positions) + "</positions>"
            + "<swe:doubleOrNilReasonTupleList>" + " ".join(values) + "</swe:doubleOrNilReasonTupleList></root>").encode("utf-8")


def test_fmi() -> None:
    if not have("update_fmi_finland_station_cache"):
        return skipped("FMI Finnland", "Modul fehlt")
    fm = importlib.import_module("update_fmi_finland_station_cache")
    cutoff = 2025
    s1, s2 = synth(1991, 2026, 96), synth(2001, 2026, 97)
    days = sorted(set(s1) | set(s2))
    # Plausibilitätsprüfung des Adapters: zu heißer Tmax, zu kalte Tmin, Tmin > Tmax
    hot, cold, flip = date(2010, 7, 1), date(2012, 1, 5), date(2014, 3, 3)
    s1[hot] = (385, 120)
    s1[cold] = (-50, -600)
    s1[flip] = (40, 50)
    raw = fmi_xml({"100001": s1, "100002": s2}, days)

    def run() -> dict:
        progress = fm.initial_progress(cutoff)
        fm.process_raw_into_progress(raw, progress, cutoff_year=cutoff)
        return progress

    prog_u = run()
    src.install_fmi_hooks(fm)
    try:
        prog_h = run()
        for sid in ("100001", "100002"):
            assert strip_pk(prog_h["records"][sid]) == prog_u["records"][sid], sid
        expect1 = {d: v for d, v in s1.items() if d.year <= cutoff and (v[0] is not None or v[1] is not None)}
        expect1[hot] = (None, 120)
        expect1[cold] = (-50, None)
        expect1.pop(flip)
        assert series_dict(prog_h["records"]["100001"]["_pk"]) == expect1
        expect2 = {d: v for d, v in s2.items() if d.year <= cutoff and (v[0] is not None or v[1] is not None)}
        assert series_dict(prog_h["records"]["100002"]["_pk"]) == expect2        # 2026 liegt nach dem Cutoff
        assert prog_h["qc_rejected_tmax"] == 1 and prog_h["qc_rejected_tmin"] == 1 and prog_h["qc_rejected_inconsistent_days"] == 1
        for sid in ("100001", "100002"):
            check_engine_vs_compact(prog_h["records"][sid]["_pk"].to_final(), prog_u["records"][sid])
    finally:
        src.uninstall_hooks()
    passed("FMI Finnland: Hook ändert nichts, Plausibilitätsprüfung und Cutoff gelten auch für die Reihe")


def test_compact_runner() -> None:
    """Gemeinsamer Ablauf der Stufe B2.2 (hier mit den SMHI-Funktionen): Cache, Hooks nur für die Baseline, Aufbau-Status."""
    if not (have("update_smhi_sweden_station_cache") and allsrc_or_none()):
        return skipped("Gemeinsamer Ablauf B2.2", "Modul fehlt")
    sm = importlib.import_module("update_smhi_sweden_station_cache")
    allsrc = allsrc_or_none()
    series = synth(1961, 2025, 98)
    cur = synth(2026, 2026, 99, gap=0, half_missing=0)
    year = 2026
    state = {"builds": 0, "hooks_during_current": None, "current_has_pk": None, "incomplete": False}
    inventory = {"97400": {"name": "Test Stockholm", "lat": 59.3, "lon": 18.1, "elevation_m": 10}}

    def build():
        if state["incomplete"]:
            raise src.BaselineIncomplete("noch nicht fertig")
        state["builds"] += 1
        records: dict = {}
        for d, (tx, tn) in sorted(series.items()):
            sm.consume_day(records, "97400", d, None if tn is None else tn / 10.0, None if tx is None else tx / 10.0)
        state["base"] = {"records": records, "inventory": inventory}

    def build_current():
        state["hooks_during_current"] = bool(src._ORIG)
        records: dict = {}
        for d, (tx, tn) in sorted(cur.items()):
            if d <= date(year, 11, 20):
                sm.consume_day(records, "97400", d, tn / 10.0, tx / 10.0)
        state["current_has_pk"] = any("_pk" in r for r in records.values())
        return {"records": records, "inventory": inventory}

    def run(ctx):
        res = src.SourceResult("smhi_test", "SMHI", "B2.2", ("SE",))
        return src._run_compact_source(
            ctx, res, label="SMHI", prefix="SMHI", install=lambda: src.install_smhi_hooks(sm), build=build,
            load_base=lambda: state["base"], to_meta=lambda inv, ids: allsrc.smhi_inventory_to_meta(inv), build_current=build_current)

    try:
        with tempfile.TemporaryDirectory() as tmp:
            ctx = src.Ctx(year=year, cache_dir=Path(tmp), log=lambda m: None)
            res = run(ctx)
            assert res.status == "ok" and sorted(res.stations) == ["SMHI:97400"] and sorted(res.engines) == ["SMHI:97400"]
            check_engine_against_series(res.engines["SMHI:97400"], series, step=31)
            assert res.current["SMHI:97400"]["TMAX"]["07-01"][0] == cur[date(year, 7, 1)][0]
            assert state["hooks_during_current"] is False and state["current_has_pk"] is False
            assert not src._ORIG                                                       # nichts bleibt installiert
            res2 = run(ctx)                                                           # Engine-Cache: keine zweite Baseline
            assert state["builds"] == 1 and sorted(res2.engines) == ["SMHI:97400"] and res2.current
            only = src.Ctx(year=year, cache_dir=Path(tmp), log=lambda m: None, baseline_only=True)
            res3 = run(only)
            assert res3.engines and not res3.current
            fresh = src.Ctx(year=year, cache_dir=Path(tmp) / "fresh", log=lambda m: None)
            state["incomplete"] = True
            spec = src.Spec("smhi_test", "SMHI", "B2.2", ("SE",), lambda c, r: run(c))
            real, real_by_key = src.SPECS, src.SPEC_BY_KEY
            src.SPECS, src.SPEC_BY_KEY = (spec,), {spec.key: spec}
            try:
                out = src.run_sources(fresh, [spec])
            finally:
                src.SPECS, src.SPEC_BY_KEY = real, real_by_key
            assert out[0].status == "building" and not out[0].stations and not src._ORIG
    finally:
        src.uninstall_hooks()
    passed("Gemeinsamer Ablauf B2.2: Engine-Cache, laufendes Jahr ohne Hooks, Aufbau-Status")


# =========================================================================== Stufe B2.3: Ungarn, Irland, Estland, Slowenien
def zip_text(text: str, name: str = "data.csv") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(name, text)
    return buf.getvalue()


def qc_expected(series: dict, tx_max: float, tx_min: float, tn_max: float, tn_min: float) -> dict:
    """Plausibilitätsprüfung der Adapter als unabhängige Rechnung: Grenzen je Element, danach Tmin > Tmax verwirft den Tag."""
    out = {}
    for d, (tx, tn) in series.items():
        if tx is not None and not (tx_min * 10 <= tx <= tx_max * 10):
            tx = None
        if tn is not None and not (tn_min * 10 <= tn <= tn_max * 10):
            tn = None
        if tx is not None and tn is not None and tn > tx:
            continue
        if tx is not None or tn is not None:
            out[d] = (tx, tn)
    return out


def inject_extremes(series: dict, hot: date, cold: date, flip: date, hot_value: int, cold_value: int) -> None:
    series[hot] = (hot_value, 120)
    series[cold] = (-50, cold_value)
    series[flip] = (40, 50)


def test_hungary() -> None:
    if not have("update_hungaromet_hungary_station_cache"):
        return skipped("HungaroMet Ungarn", "Modul fehlt")
    hu = importlib.import_module("update_hungaromet_hungary_station_cache")
    cutoff = 2025
    long_s = synth(1951, 2026, 101)
    habp_s = synth(1991, 2026, 102)
    hot, cold, flip = date(2003, 8, 10), date(1963, 1, 7), date(2005, 5, 5)
    inject_extremes(long_s, hot, cold, flip, 470, -470)                    # > 45 °C, < -45 °C, Tmin > Tmax
    fmt = lambda v: "" if v is None else f"{v / 10:.1f}"
    tx_zip = zip_text("Time;tx\n" + "\n".join(f"{d:%Y%m%d};{fmt(v[0])}" for d, v in sorted(long_s.items()) if v[0] is not None) + "\n")
    tn_zip = zip_text("Time;tn\n" + "\n".join(f"{d:%Y%m%d};{fmt(v[1])}" for d, v in sorted(long_s.items()) if v[1] is not None) + "\n")
    habp_zip = zip_text("StationNumber;Time;r;tn;tx\n" + "\n".join(
        f"13704;{d:%Y%m%d};0.0;{fmt(v[1])};{fmt(v[0])}" for d, v in sorted(habp_s.items())) + "\n")

    def run() -> tuple:
        stats = {"qc_rejected_tmax": 0, "qc_rejected_tmin": 0, "qc_rejected_inconsistent_days": 0}
        tx_map, tn_map = hu.parse_long_zip(tx_zip, cutoff_year=cutoff), hu.parse_long_zip(tn_zip, cutoff_year=cutoff)
        rec_long = hu.empty_record()
        for d in sorted(set(tx_map) | set(tn_map)):
            tn, tx = hu.qc_values(tn_map.get(d), tx_map.get(d), stats)
            hu.consume_day(rec_long, d, tn, tx, "HUNGAROMET_LONG_ORIGINAL")
        sid, rows = hu.parse_obs_zip(habp_zip, cutoff_year=cutoff)
        rec_habp = hu.empty_record()
        for d, tn0, tx0 in rows:
            tn, tx = hu.qc_values(tn0, tx0, stats)
            hu.consume_day(rec_habp, d, tn, tx, "HUNGAROMET_HABP_HIST")
        assert sid == "13704"
        return rec_long, rec_habp, stats

    long_u, habp_u, stats_u = run()
    src.install_hungary_hooks(hu)
    try:
        long_h, habp_h, stats_h = run()
        assert strip_pk(long_h) == long_u and strip_pk(habp_h) == habp_u and stats_h == stats_u
        exp_long = {d: v for d, v in qc_expected(long_s, 45.0, -45.0, 45.0, -45.0).items() if d.year <= cutoff}
        assert series_dict(long_h["_pk"]) == exp_long
        exp_habp = {d: v for d, v in qc_expected(habp_s, 45.0, -45.0, 45.0, -45.0).items() if d.year <= cutoff}
        assert series_dict(habp_h["_pk"]) == exp_habp
        assert stats_h["qc_rejected_tmax"] == 1 and stats_h["qc_rejected_tmin"] == 1 and stats_h["qc_rejected_inconsistent_days"] == 1
        check_engine_vs_compact(long_h["_pk"].to_final(), long_u)
        check_engine_vs_compact(habp_h["_pk"].to_final(), habp_u)
    finally:
        src.uninstall_hooks()
    passed("HungaroMet Ungarn: Hook ändert nichts, Langreihe + HABP mit Plausibilitätsprüfung und Cutoff")


def test_ireland() -> None:
    if not have("update_met_eireann_ireland_station_cache"):
        return skipped("Met Éireann Irland", "Modul fehlt")
    ie = importlib.import_module("update_met_eireann_ireland_station_cache")
    from concurrent.futures import ThreadPoolExecutor
    cutoff = 2025
    stations = {str(100 + i): synth(1961 + 5 * i, 2026, 110 + i) for i in range(4)}
    hot, cold, flip = date(1999, 7, 20), date(1987, 1, 12), date(2009, 6, 6)
    inject_extremes(stations["100"], hot, cold, flip, 520, -520)            # > 50 °C (Tmax), < -50 °C (Tmin), Tmin > Tmax
    fmt = lambda v: "" if v is None else f"{v / 10:.1f}"

    def csv_for(series: dict) -> bytes:
        out = ["Station Name: Test", "Station Height: 10 M", "", "date,ind,maxtp,ind,mintp,igmin,gmin"]
        for d, (tx, tn) in sorted(series.items()):
            out.append(f"{d.strftime('%d-%b-%Y').lower()},0,{fmt(tx)},0,{fmt(tn)},0,")
        return ("\n".join(out) + "\n").encode("utf-8")

    raws = {sid: csv_for(series) for sid, series in stations.items()}

    def parse(sid: str):
        qc = {}
        return ie.parse_daily_file(raws[sid], cutoff, qc), qc

    unhooked = {sid: parse(sid) for sid in stations}
    src.install_rec_day_hooks(ie)
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:                      # wie im Adapter: Parsen in Worker-Threads
            hooked = dict(zip(stations, pool.map(parse, stations)))
        for sid, series in stations.items():
            (res_h, qc_h), (res_u, qc_u) = hooked[sid], unhooked[sid]
            assert qc_h == qc_u
            assert strip_pk(res_h["record"]) == res_u["record"]
            expect = {d: v for d, v in qc_expected(series, 50.0, -45.0, 45.0, -50.0).items() if d.year <= cutoff}
            assert series_dict(res_h["record"]["_pk"]) == expect, sid
            check_engine_vs_compact(res_h["record"]["_pk"].to_final(), res_u["record"])
        assert hooked["100"][1]["qc_rejected_tmax"] == 1 and hooked["100"][1]["qc_rejected_tmin"] == 1
    finally:
        src.uninstall_hooks()
    passed("Met Éireann Irland: Hook ändert nichts, Plausibilitätsprüfung, Parsen in Threads sicher")


def test_estonia() -> None:
    if not have("update_ilmateenistus_estonia_station_cache"):
        return skipped("Estland", "Modul fehlt")
    ee = importlib.import_module("update_ilmateenistus_estonia_station_cache")
    cutoff = 2025
    code = ee.ACTIVE_STATION_CODES[0]
    series = synth(1991, 2026, 120)
    flip = date(2004, 4, 4)
    series[flip] = (40, 50)                                                  # Tmin > Tmax wird verworfen

    def rows_for(year: int) -> list:
        rows = []
        for d, (tx, tn) in sorted(series.items()):
            if d.year != year:
                continue
            base = {"jaam_kood": code, "aasta": d.year, "kuu": d.month, "paev": d.day}
            if tx is not None:
                rows.append({**base, "element_kood": ee.PARAM_TMAX, "vaartus": tx / 10.0})
            if tn is not None:
                rows.append({**base, "element_kood": ee.PARAM_TMIN, "vaartus": tn / 10.0})
        rows.append({"jaam_kood": "ZZZZZZ01", "element_kood": ee.PARAM_TMAX, "aasta": year, "kuu": 7, "paev": 1, "vaartus": 99.0})
        return rows

    def run() -> dict:
        progress = ee.initial_progress(cutoff)
        for year in range(1991, 2027):
            ee.process_year(rows_for(year), progress, {}, cutoff)
        return progress

    prog_u = run()
    src.install_rec_day_hooks(ee)
    try:
        prog_h = run()
        assert strip_pk(prog_h["records"][code]) == prog_u["records"][code] and list(prog_h["records"]) == [code]
        assert prog_h["qc_rejected_inconsistent_days"] == prog_u["qc_rejected_inconsistent_days"] == 1
        expect = {d: v for d, v in series.items() if d.year <= cutoff and d != flip and (v[0] is not None or v[1] is not None)}
        assert series_dict(prog_h["records"][code]["_pk"]) == expect
        final = prog_h["records"][code]["_pk"].to_final()
        check_engine_vs_compact(final, prog_u["records"][code])
        # Reihe beginnt 1991: kein Klimamittel für 1961-1990, das für 1991-2020 ist vorhanden
        ri_6190, ri_9120 = E.REF_KEYS.index("1961_1990"), E.DEFAULT_REF_INDEX
        assert all(E.normal_hundredths(final["TMAX"], ri_6190, p) is None for p in range(366))
        assert any(E.normal_hundredths(final["TMAX"], ri_9120, p) is not None for p in range(366))
    finally:
        src.uninstall_hooks()
    passed("Estland: Hook ändert nichts, Tmin > Tmax verworfen, Reihe ab 1991 ohne Mittel 1961-1990")


def slovenia_month_text(series: dict, year: int, month: int) -> str:
    fmt = lambda v: "" if v is None else f"{v / 10:.1f}"
    lines = ["Postaja: Test", "dan\ttmin\ttmax"]
    for day in range(1, calendar.monthrange(year, month)[1] + 1):
        tx, tn = series.get(date(year, month, day), (None, None))
        lines.append(f"{day}\t{fmt(tn)}\t{fmt(tx)}")
    return "\n".join(lines) + "\n"


def test_slovenia() -> None:
    if not have("update_arso_slovenia_station_cache"):
        return skipped("ARSO Slowenien", "Modul fehlt")
    slo = importlib.import_module("update_arso_slovenia_station_cache")
    series = synth(1961, 2025, 130)
    hot, cold, flip = date(2003, 8, 10), date(1963, 1, 7), date(2005, 5, 5)
    inject_extremes(series, hot, cold, flip, 660, -660)                      # > 65 °C, < -65 °C, Tmin > Tmax
    months = [(y, m) for y in range(1961, 2026) for m in range(1, 13)]

    def run() -> tuple:
        rec, counters = slo.empty_record(), {}
        for year, month in months:
            for d, tmin, tmax in slo.parse_month_text(slovenia_month_text(series, year, month), "192", year, month):
                tmin, tmax = slo.qc_values(tmin, tmax, counters)
                slo.consume_day(rec, d, tmin, tmax)
        return rec, counters

    rec_u, counters_u = run()
    src.install_rec_day_hooks(slo)
    try:
        rec_h, counters_h = run()
        assert strip_pk(rec_h) == rec_u and counters_h == counters_u
        expect = qc_expected(series, 65.0, -55.0, 55.0, -65.0)
        assert series_dict(rec_h["_pk"]) == expect
        check_engine_vs_compact(rec_h["_pk"].to_final(), rec_u)
    finally:
        src.uninstall_hooks()
    passed("ARSO Slowenien: Hook ändert nichts, Monatstabellen + Plausibilitätsprüfung ergeben die Reihe")


def test_slovenia_runner() -> None:
    """run_slovenia mit dem echten main() des Adapters (Netz ersetzt): argv, SystemExit, ID 346, Engine-Cache, Aufbau-Status."""
    allsrc = allsrc_or_none()
    if not (have("update_arso_slovenia_station_cache") and allsrc):
        return skipped("Quellenlauf Slowenien", "Modul fehlt")
    slo = importlib.import_module("update_arso_slovenia_station_cache")
    cur_mod = importlib.import_module("update_arso_slovenia_current")
    year = 2026
    s192, s193, s346 = synth(1961, 2025, 140), synth(2000, 2010, 141), synth(1990, 2025, 142)
    both = {"192": s192, "193": s193, "346": s346}
    cur = synth(year, year, 143, gap=0, half_missing=0)
    inventory = {sid: {"id": sid, "name": f"ST {sid}", "label": "", "start_year": a, "end_year": b, "lat": None, "lon": None,
                       "elevation_m": None, "source": slo.SOURCE, "network": slo.NETWORK, "country": "Slovenia", "country_code": "SI"}
                 for sid, a, b in (("192", 1961, None), ("193", 2000, 2010), ("346", 1990, None))}
    calls = {"months": 0}

    def fake_fetch(task):
        sid, y, m = task
        calls["months"] += 1
        return {"task": task, "key": slo.task_key(task), "url": "x", "status": "ok",
                "rows": slo.parse_month_text(slovenia_month_text(both[sid], y, m), sid, y, m)}

    def fake_current(cache_dir, y, workers=12, through_month=None):
        records = {}
        for sid in both:
            rec = slo.empty_record()
            for d, (tx, tn) in sorted(cur.items()):
                if d <= date(year, 11, 20):
                    slo.consume_day(rec, d, tn / 10.0, tx / 10.0)               # echter Adapterpfad, hook-empfindlich
            records[sid] = rec
        path = Path(cache_dir) / f"arso_current_{y}.pkl.gz"
        slo.atomic_pickle_gz(path, {"complete": True, "records": records, "inventory": inventory})
        return path

    meta = {"192": {"name": "ST 192", "lat": 46.06, "lon": 14.51, "elevation_m": 299.0},
            "193": {"name": "ST 193", "lat": 46.5, "lon": 15.6, "elevation_m": 270.0}}
    saved = (slo.load_inventory, slo.fetch_month, cur_mod.build_current, allsrc._load_slovenia_map_metadata, allsrc.SLOVENIA_EXPECTED_MAP_READY)
    slo.load_inventory = lambda: (inventory, "test")
    slo.fetch_month, cur_mod.build_current = fake_fetch, fake_current
    allsrc._load_slovenia_map_metadata, allsrc.SLOVENIA_EXPECTED_MAP_READY = (lambda: meta), 2
    argv_before = list(sys.argv)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ctx = src.Ctx(year=year, cache_dir=Path(tmp), log=lambda m: None)
            spec = src.SPEC_BY_KEY["arso_si"]
            res = src.run_slovenia(ctx, src.SourceResult(spec.key, spec.label, spec.stage, spec.countries))
            assert sys.argv == argv_before and not src._ORIG
            assert res.status == "ok", res.message
            assert sorted(res.stations) == ["ARSO:192", "ARSO:193"]                # 346 bleibt draußen
            assert sorted(res.engines) == ["ARSO:192", "ARSO:193"] and sorted(res.current) == ["ARSO:192", "ARSO:193"]
            check_engine_against_series(res.engines["ARSO:192"], s192, step=31)
            assert res.current["ARSO:192"]["TMAX"]["07-01"][0] == cur[date(year, 7, 1)][0]
            cur_file = slo.load_pickle_gz(ctx.adapters_dir / f"arso_current_{year}.pkl.gz")
            assert all("_pk" not in r for r in cur_file["records"].values())        # laufendes Jahr ohne Erfassung
            months_after_build = calls["months"]
            res2 = src.run_slovenia(ctx, src.SourceResult(spec.key, spec.label, spec.stage, spec.countries))
            assert res2.status == "ok" and calls["months"] == months_after_build and sorted(res2.engines) == sorted(res.engines)
            # Zeitlimit 0: Baseline unvollständig -> "building", kein Teilzustand, kein SystemExit
            part = src.Ctx(year=year, cache_dir=Path(tmp) / "partial", log=lambda m: None, max_runtime_minutes=0.0)
            real, real_by_key = src.SPECS, src.SPEC_BY_KEY
            src.SPECS, src.SPEC_BY_KEY = (spec,), {spec.key: spec}
            try:
                out = src.run_sources(part, [spec])
            finally:
                src.SPECS, src.SPEC_BY_KEY = real, real_by_key
            assert out[0].status == "building" and not out[0].stations and sys.argv == argv_before
            # nächster Lauf setzt fort und wird fertig
            more = src.Ctx(year=year, cache_dir=Path(tmp) / "partial", log=lambda m: None)
            assert src.run_slovenia(more, src.SourceResult(spec.key, spec.label, spec.stage, spec.countries)).status == "ok"
            # main() beendet sich per SystemExit (ungültige Argumente, harter Abbruch): Fehlerstatus statt Programmabbruch
            real_main = slo.main

            def exiting(code):
                def _main():
                    raise SystemExit(code)
                return _main

            src.SPECS, src.SPEC_BY_KEY = (spec,), {spec.key: spec}
            try:
                for i, (code, want) in enumerate((("--workers muss >= 1 sein.", "failed"), (0, "building"))):
                    slo.main = exiting(code)
                    ctx_x = src.Ctx(year=year, cache_dir=Path(tmp) / f"exit{i}", log=lambda m: None)
                    try:
                        out = src.run_sources(ctx_x, [spec])
                    except SystemExit:
                        raise AssertionError("SystemExit aus main() darf den Gesamtlauf nicht beenden")
                    assert out[0].status == want and not out[0].stations and sys.argv == argv_before, (code, out[0].status)
                    if want == "failed":
                        assert "abgebrochen" in out[0].message and "workers" in out[0].message
            finally:
                slo.main = real_main
                src.SPECS, src.SPEC_BY_KEY = real, real_by_key
    finally:
        slo.load_inventory, slo.fetch_month, cur_mod.build_current, allsrc._load_slovenia_map_metadata, allsrc.SLOVENIA_EXPECTED_MAP_READY = saved
        src.uninstall_hooks()
        sys.argv = argv_before
    passed("Quellenlauf Slowenien: echtes main() im selben Prozess, ID 346 draußen, Fortsetzung nach Zeitlimit")


def test_chmi_packed() -> None:
    allsrc = allsrc_or_none()
    series = synth(1961, 2025, 91)
    missing = -32768
    days = sorted(series)
    record = {
        "ordinals": [d.toordinal() for d in days],
        "tmax_tenths": [missing if series[d][0] is None else series[d][0] for d in days],
        "tmin_tenths": [missing if series[d][1] is None else series[d][1] for d in days],
    }
    ser = src.series_from_chmi_packed(record, missing)
    assert series_dict(ser) == only_present(series)
    final = ser.to_final()
    check_engine_against_series(final, series, step=23)
    if allsrc is not None:
        chmi = importlib.import_module("update_chmi_czechia_station_cache") if have("update_chmi_czechia_station_cache") else None
        if chmi is not None and hasattr(chmi, "MISSING_I16"):
            assert chmi.MISSING_I16 == missing
        state = allsrc.chmi_packed_to_core_states({"X": record})["CHMI:X"]
        check_engine_vs_core_state(final, state)
    assert src.series_from_chmi_packed({"ordinals": [], "tmax_tenths": [], "tmin_tenths": []}, missing) is None
    passed("CHMI: gepackte Tagesreihe -> Reihe -> Engine, Rekorde wie im bestehenden Skript")


# =========================================================================== Export, Quellenlauf, Kommandozeile
def fake_meta(sid: str, cc: str = "XX", lat: float = 50.0, lon: float = 10.0, source: str = "TEST"):
    return core.StationMeta(sid, lat, lon, 100.0, f"Station {sid}", cc, cc, source, "Testregel")


def current_from_series(series: dict, year: int, upto: date) -> dict:
    out = {"TMAX": {}, "TMIN": {}}
    for d, (tx, tn) in series.items():
        if d.year == year and d <= upto:
            mmdd = d.strftime("%m-%d")
            if tx is not None:
                out["TMAX"][mmdd] = (tx, int(d.strftime("%Y%m%d")))
            if tn is not None:
                out["TMIN"][mmdd] = (tn, int(d.strftime("%Y%m%d")))
    return out


def expected_anomaly(series: dict, ref_index: int, element: int, mmdd: str, value10: int):
    ok, nrm = brute_normal(series, ref_index, element, mmdd)
    return None if nrm is None else int(math.floor((value10 * 10.0 - nrm) / 10.0 + 0.5))


def build_export_fixture(year: int = 2026):
    """Quelle A (ok, 3 Stationen: mit Referenz / ohne Engine / zu kurze Reihe), B (failed), C (planned), D (building)."""
    s1 = synth(1981, 2025, 101, gap=0.01)
    s3 = synth(2016, 2025, 103)
    cur_end = date(year, 11, 20)
    c1 = synth(year, year, 111, gap=0.0, half_missing=0.0)
    c2 = synth(year, year, 112, gap=0.0, half_missing=0.0)
    c3 = synth(year, year, 113, gap=0.0, half_missing=0.0)
    # S1: am 1. Juli ein neuer Tmax-Rekord, am 2. Juli ein eingestellter, am 3. Juli kein Rekord; am 5. Juli ein neuer Tmin-Tiefrekord
    pos = lambda m, d: E.POS[f"{m:02d}-{d:02d}"]
    base_final = src_finalize(s1)
    hi1 = E.record_at(base_final["TMAX"], "hi", pos(7, 1))[0]
    hi2 = E.record_at(base_final["TMAX"], "hi", pos(7, 2))[0]
    lo5 = E.record_at(base_final["TMIN"], "lo", pos(7, 5))[0]
    tn1 = c1[date(year, 7, 1)][1]
    c1[date(year, 7, 1)] = (hi1 + 5, tn1)
    c1[date(year, 7, 2)] = (hi2, c1[date(year, 7, 2)][1])
    c1[date(year, 7, 3)] = (E.record_at(base_final["TMAX"], "hi", pos(7, 3))[0] - 20, c1[date(year, 7, 3)][1])
    c1[date(year, 7, 5)] = (c1[date(year, 7, 5)][0], lo5 - 3)
    sid1, sid2, sid3, sid4 = "A:1", "A:2", "A:3", "A:4"
    cur = {sid1: current_from_series(c1, year, cur_end), sid2: current_from_series(c2, year, cur_end),
           sid3: current_from_series(c3, year, cur_end)}
    cur[sid4] = {"TMAX": {"11-21": (50, int(f"{year}1121"))}, "TMIN": {"11-21": (10, int(f"{year}1121"))}}     # nur der Tag nach dem Standarddatum
    res_a = src.SourceResult("test_a", "Test A", "A", ("XX",), status="ok", message="ok")
    res_a.stations = {sid1: fake_meta(sid1, "AT"), sid2: fake_meta(sid2, "AT", 49.0, 11.0), sid3: fake_meta(sid3, "DE", 48.0, 9.0),
                      sid4: fake_meta(sid4, "DE", 47.0, 8.0)}
    res_a.engines = {sid1: base_final, sid3: src_finalize(s3)}
    res_a.current = cur
    res_b = src.SourceResult("test_b", "Test B", "A", ("NL",), status="failed", message="RuntimeError: boom")
    res_c = src.SourceResult("test_c", "Test C", "B2.2", ("DK",), status="planned", message="Adapter noch nicht angebunden")
    res_d = src.SourceResult("test_d", "Test D", "B2.1", ("ES",), status="building", message="AEMET-Baseline im Aufbau: Fenster 100/1000")
    return [res_a, res_b, res_c, res_d], {"s1": s1, "s3": s3, "c1": c1, "c2": c2, "c3": c3, "sid": (sid1, sid2, sid3, sid4)}


def src_finalize(series: dict):
    ser = E.Series()
    for d, (tx, tn) in series.items():
        ser.add(d.year, d.month, d.day, tx, tn)
    return ser.to_final()


def read_gz_json(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        import json
        return json.load(handle)


def test_export() -> None:
    import json
    import shutil
    year = 2026
    results, fx = build_export_fixture(year)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "anomaly_map"
        index = emap.write_map(out, results, year, generated_at="2026-11-27T05:00:00+00:00", log=lambda m: None)
        emap.validate_output(out)
        sid1, sid2, sid3, sid4 = fx["sid"]
        stations = read_gz_json(out / "stations.json.gz")
        ids = [r[0] for r in stations["stations"]]
        assert ids == sorted(ids) == [sid1, sid2, sid3, sid4]
        idx = {sid: i for i, sid in enumerate(ids)}
        assert stations["stations_id"] == index["stations_id"]
        # Datum der letzten Messung je Station (unabhängig aus den Eingabeserien): S1–S3 bis 20.11., S4 nur am 21.11.
        assert stations["fields"] == emap.STATION_FIELDS and index["station_fields"] == emap.STATION_FIELDS
        last = {r[0]: r[emap.STATION_FIELDS.index("last_date")] for r in stations["stations"]}
        assert last == {sid1: f"{year}-11-20", sid2: f"{year}-11-20", sid3: f"{year}-11-20", sid4: f"{year}-11-21"}, last
        assert index["latest_date_any"] >= max(last.values())
        # Standarddatum: der 21.11. hat nur 1 von 4 Stationen (<50 %) -> der 20.11. ist der Datenstand
        assert index["default_date"] == f"{year}-11-20", index["default_date"]
        assert index["day_station_counts"]["11-21"] == 1 and index["day_station_counts"]["11-20"] == 3
        assert not (out / "calendar" / "02-29.json.gz").exists()                # 2026 ist kein Schaltjahr

        # --- Tageszeilen gegen unabhängige Rechnung
        s1, c1 = fx["s1"], fx["c1"]
        for mmdd in ("01-15", "07-01", "07-02", "07-03", "07-05", "11-20"):
            day = read_gz_json(out / "calendar" / f"{mmdd}.json.gz")
            assert day["fields"] == emap.DAY_FIELDS and day["date"] == f"{year}-{mmdd}"
            row = next(r for r in day["rows"] if r[0] == idx[sid1])
            f = dict(zip(emap.DAY_FIELDS, row))
            d = date(year, int(mmdd[:2]), int(mmdd[3:]))
            tx, tn = c1[d]
            assert f["tx"] == tx and f["tn"] == tn
            assert f["tx_anom"] == expected_anomaly(s1, E.DEFAULT_REF_INDEX, 0, mmdd, tx), mmdd
            assert f["tn_anom"] == expected_anomaly(s1, E.DEFAULT_REF_INDEX, 1, mmdd, tn), mmdd
            vals_x = [v[0] for dd, v in s1.items() if dd.strftime("%m-%d") == mmdd and v[0] is not None]
            vals_n = [v[1] for dd, v in s1.items() if dd.strftime("%m-%d") == mmdd and v[1] is not None]
            assert f["tx_hi"] == max(vals_x) and f["tx_lo"] == min(vals_x) and f["tx_years"] == len(vals_x)
            assert f["tn_hi"] == max(vals_n) and f["tn_lo"] == min(vals_n) and f["tn_years"] == len(vals_n)
            assert f["tm"] == int(math.floor((tx + tn) / 2.0 + 0.5))
            tm_series = {dd: (None if v[0] is None or v[1] is None else v[0] + v[1], None) for dd, v in s1.items()}
            ok, nrm = brute_normal(tm_series, E.DEFAULT_REF_INDEX, 0, mmdd)
            want = None if nrm is None else int(math.floor(((tx + tn) * 10.0 - nrm) / 20.0 + 0.5))
            assert f["tm_anom"] == want, (mmdd, f["tm_anom"], want)
        # Rekordstatus
        def fld(mmdd, name):
            day = read_gz_json(out / "calendar" / f"{mmdd}.json.gz")
            row = next(r for r in day["rows"] if r[0] == idx[sid1])
            return dict(zip(emap.DAY_FIELDS, row))[name]
        assert fld("07-01", "tx_hi_status") == 1          # gebrochen
        assert fld("07-02", "tx_hi_status") == 2          # eingestellt
        assert fld("07-03", "tx_hi_status") == 0
        assert fld("07-05", "tn_lo_status") == 1          # Tmin-Tiefrekord
        # --- Station ohne Engine: Wert bleibt sichtbar, alles andere ausdrücklich leer
        day = read_gz_json(out / "calendar" / "07-01.json.gz")
        f2 = dict(zip(emap.DAY_FIELDS, next(r for r in day["rows"] if r[0] == idx[sid2])))
        assert f2["tx"] is not None and f2["tx_anom"] is None and f2["tn_anom"] is None and f2["tm_anom"] is None
        assert f2["tx_hi"] is None and f2["tx_hi_status"] == 0 and f2["tx_years"] == 0
        # --- Station mit zu kurzer Reihe (10 Jahre): Rekorde da, Klimamittel nirgends
        f3 = dict(zip(emap.DAY_FIELDS, next(r for r in day["rows"] if r[0] == idx[sid3])))
        assert f3["tx_hi"] is not None and f3["tx_years"] >= 9 and f3["tx_anom"] is None and f3["tn_anom"] is None
        # --- Referenzdateien: S1 mit passenden Referenzen, S2/S3 nie
        for ri, key in enumerate(E.REF_KEYS):
            if ri == E.DEFAULT_REF_INDEX:
                assert not (out / "calendar_ref" / key).exists()
                continue
            ref_day = read_gz_json(out / "calendar_ref" / key / "07-01.json.gz")
            rows = {r[0]: r for r in ref_day["rows"]}
            assert idx[sid2] not in rows and idx[sid3] not in rows
            want_x = expected_anomaly(s1, ri, 0, "07-01", c1[date(year, 7, 1)][0])
            if want_x is None:
                assert idx[sid1] not in rows or rows[idx[sid1]][1] is None
            else:
                assert rows[idx[sid1]][1] == want_x
        # 1951-1980 hat für S1 (ab 1981) nirgends eine Referenz -> Station fehlt in der Referenzdatei
        r0 = read_gz_json(out / "calendar_ref" / "1951_1980" / "07-01.json.gz")
        assert idx[sid1] not in {r[0] for r in r0["rows"]}
        # --- Index: Quellenstatus, Fehlend-Liste, keine stillen Ersatzquellen
        by_key = {s["key"]: s for s in index["sources"]}
        assert [s["status"] for s in index["sources"]] == ["ok", "failed", "planned", "building"]
        assert by_key["test_b"]["stations"] == 0 and by_key["test_c"]["stations"] == 0 and by_key["test_d"]["stations"] == 0
        assert {m["source"] for m in index["missing"]} == {"test_b", "test_c", "test_d"}
        assert index["complete"] is False
        assert by_key["test_a"]["stations"] == 4 and by_key["test_a"]["stations_with_engine"] == 2
        assert by_key["test_a"]["on_default_date"]["stations"] == 3
        assert by_key["test_a"]["on_default_date"]["with_anomaly"] == 1
        assert index["by_country_default_date"]["AT"] == {"stations": 2, "with_anomaly": 1, "source": "test_a"}
        assert index["tmean"]["computed"] is True and index["default_reference"] == "1991_2020"
        assert index["normals_rule"]["min_reference_years"] == 20 and index["normals_rule"]["min_valid_fraction"] == 0.8
        assert index["record_year_options"] == [30, 50, 75, 100]
        assert [r["key"] for r in index["references"]] == ["1951_1980", "1961_1990", "1971_2000", "1981_2010", "1991_2020"]
        # --- Prüfung schlägt bei beschädigtem Export an
        broken = Path(tmp) / "broken"
        shutil.copytree(out, broken)
        (broken / "calendar_ref" / "1961_1990" / "11-20.json.gz").unlink()
        try:
            emap.validate_output(broken)
            raise AssertionError("fehlende Referenzdatei muss auffallen")
        except Exception as exc:
            assert "AssertionError" not in type(exc).__name__
        idx_path = broken / "index.json"
        payload = json.loads(idx_path.read_text(encoding="utf-8"))
        payload["sources"][1]["stations"] = 5                                    # nicht-ok-Quelle mit Stationen = Quellenwechsel
        shutil.copytree(out, Path(tmp) / "broken2")
        (Path(tmp) / "broken2" / "index.json").write_text(json.dumps(payload), encoding="utf-8")
        try:
            emap.validate_output(Path(tmp) / "broken2")
            raise AssertionError("Quellenwechsel muss auffallen")
        except RuntimeError as exc:
            assert "Quellenwechsel" in str(exc)
        # --- Deterministisch: gleiche Eingabe = byte-identische Dateien (kein Git-Rauschen)
        out2 = Path(tmp) / "again"
        emap.write_map(out2, results, year, generated_at="2026-11-27T05:00:00+00:00", log=lambda m: None, previous_dir=out)
        files1 = sorted(p.relative_to(out) for p in out.rglob("*") if p.is_file())
        files2 = sorted(p.relative_to(out2) for p in out2.rglob("*") if p.is_file())
        assert files1 == files2 and all((out / p).read_bytes() == (out2 / p).read_bytes() for p in files1)
        # --- Sicherheit: fremdes Verzeichnis wird nicht gelöscht
        foreign = Path(tmp) / "europe_stations"
        foreign.mkdir()
        (foreign / "stations.json").write_text("{}", encoding="utf-8")
        try:
            emap.write_map(foreign, results, year, log=lambda m: None)
            raise AssertionError("fremdes Verzeichnis darf nicht gelöscht werden")
        except RuntimeError as exc:
            assert "nichts gelöscht" in str(exc)
        assert (foreign / "stations.json").exists()
        # --- keine Daten: klare Fehlermeldung
        try:
            emap.write_map(Path(tmp) / "nothing", [results[1], results[2]], year, log=lambda m: None)
            raise AssertionError
        except RuntimeError as exc:
            assert "nichts zu exportieren" in str(exc)
    passed("Export: Zeilen = unabhängige Rechnung, Fehlend-Status ausdrücklich, deterministisch, Schutz vor Löschen")


def test_validate_last_date() -> None:
    """validate_output weist ein ungültiges oder in der Zukunft liegendes Datum der letzten Messung ab."""
    import copy
    year = 2026
    results, fx = build_export_fixture(year)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "anomaly_map"
        emap.write_map(out, results, year, generated_at="2026-11-27T05:00:00+00:00", log=lambda m: None)
        emap.validate_output(out)
        good = read_gz_json(out / "stations.json.gz")
        col = emap.STATION_FIELDS.index("last_date")
        def attempt(mutate) -> bool:
            payload = copy.deepcopy(good)
            mutate(payload)
            emap._gz_json(out / "stations.json.gz", payload)
            try:
                emap.validate_output(out)
                return False
            except RuntimeError:
                return True
        assert attempt(lambda p: p["stations"][0].__setitem__(col, "kein-datum"))                 # Format (sortiert hinter den Datenstand)
        assert attempt(lambda p: p["stations"][0].__setitem__(col, "2026-1-5"))                   # Format (sortiert vor dem Datenstand)
        assert attempt(lambda p: p["stations"][0].__setitem__(col, "2026-02-03T00:00"))           # Format mit Uhrzeit
        assert attempt(lambda p: p["stations"][0].__setitem__(col, "2027-01-01"))                 # nach dem Datenstand
        assert attempt(lambda p: p["stations"][0].pop())                                          # Zeile zu kurz
        assert attempt(lambda p: p.__setitem__("fields", p["fields"][:-1]))                       # Feldliste ohne last_date
        emap._gz_json(out / "stations.json.gz", good)
        emap.validate_output(out)                                                               # unverändert gültig
        payload = copy.deepcopy(good); payload["stations"][0][col] = None                       # unbekannt ist erlaubt
        emap._gz_json(out / "stations.json.gz", payload)
        emap.validate_output(out)
    passed("Validierung: Datum der letzten Messung (Format, Zukunft, Zeilenbreite, Feldliste, unbekannt erlaubt)")


def test_last_value_date() -> None:
    """Datum der letzten Messung: letzter Tag mit Wert, Lücken und Platzhalter ohne Wert zählen nicht, Schalttag in Nichtschaltjahr wird ignoriert."""
    from types import SimpleNamespace
    def res(cur):
        return SimpleNamespace(current={"s": cur})
    f = emap.last_value_date
    assert f(res({"TMAX": {"03-05": (100, 1), "09-30": (150, 1)}, "TMIN": {"10-02": (20, 1)}}), "s", 2026) == "2026-10-02"
    assert f(res({"TMAX": {"03-05": (100, 1), "09-30": (None, 1)}}), "s", 2026) == "2026-03-05"           # Platzhalter ohne Wert
    assert f(res({"TMAX": {"03-05": (100, 1), "11-30": None}, "TMIN": {"12-31": (None, 0)}}), "s", 2026) == "2026-03-05"
    assert f(res({"TMAX": {"02-29": (100, 1)}}), "s", 2026) is None                                       # 2026 hat keinen 29.02.
    assert f(res({"TMAX": {"02-29": (100, 1), "02-28": (90, 1)}}), "s", 2024) == "2024-02-29"
    assert f(res({}), "s", 2026) is None and f(res({"TMAX": {}, "TMIN": {}}), "s", 2026) is None
    passed("Datum der letzten Messung je Station")


def test_export_leap_day() -> None:
    year = 2028
    s1 = synth(1981, 2025, 121, gap=0.0, half_missing=0.0)
    c1 = synth(year, year, 122, gap=0.0, half_missing=0.0)
    res = src.SourceResult("t", "T", "A", ("XX",), status="ok")
    res.stations = {"T:1": fake_meta("T:1")}
    res.engines = {"T:1": src_finalize(s1)}
    res.current = {"T:1": current_from_series(c1, year, date(year, 3, 10))}
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "m"
        index = emap.write_map(out, [res], year, generated_at="x", log=lambda m: None)
        emap.validate_output(out)
        day = read_gz_json(out / "calendar" / "02-29.json.gz")
        row = dict(zip(emap.DAY_FIELDS, day["rows"][0]))
        n_leap = sum(1 for y in range(1981, 2026) if y % 4 == 0)                  # 11 Schaltjahre
        assert row["tx_years"] == n_leap and row["tn_years"] == n_leap
        assert row["tx_anom"] == expected_anomaly(s1, E.DEFAULT_REF_INDEX, 0, "02-29", c1[date(year, 2, 29)][0])
    passed("Export: 29. Februar (Messjahre = nur Schaltjahre, Anomalie wie Brute-Force)")


def test_runner() -> None:
    keys = lambda specs: [s.key for s in specs]
    assert keys(src.select_specs(None)) == ["dwd_de", "meteofrance_fr", "chmi_cz", "ghcn_rest", "geosphere_at", "imgw_pl",
                                           "meteoswiss_ch", "knmi_nl", "rmi_be", "aemet_es", "dmi_dk", "smhi_se", "frost_no", "fmi_fi",
                                           "hungaromet_hu", "meteireann_ie", "ilmateenistus_ee", "arso_si"]
    assert keys(src.select_specs(["A"])) == ["dwd_de", "meteofrance_fr", "chmi_cz", "ghcn_rest"]
    assert keys(src.select_specs(["dwd_de", "A"]))[:2] == ["dwd_de", "meteofrance_fr"] and len(src.select_specs(["dwd_de", "A"])) == 4
    try:
        src.select_specs(["xx"])
        raise AssertionError
    except ValueError:
        pass
    assert src.classify_error(src.BaselineIncomplete("x")) == "building"
    assert src.classify_error(RuntimeError("Météo-France Schnellpass noch unvollständig: 3 von 400")) == "building"
    assert src.classify_error(RuntimeError("HTTP 500")) == "failed"
    assert src.classify_error(RuntimeError("HungaroMet-Laufzeitgrenze erreicht; Zwischenstand gespeichert. Workflow erneut starten.")) == "building"
    assert src.classify_error(RuntimeError("Met-Éireann-Laufzeitgrenze erreicht; Zwischenstand gespeichert.")) == "building"

    def ok_run(ctx, res):
        res.stations = {"X:1": fake_meta("X:1")}
        res.current = {"X:1": {"TMAX": {}, "TMIN": {}}}
        res.engines = {"X:1": {}}
        res.status, res.message = "ok", "fein"
        return res

    def boom(ctx, res):
        res.stations = {"Y:1": fake_meta("Y:1")}               # Teilzustand darf nicht durchsickern
        raise RuntimeError("boom")

    def incomplete(ctx, res):
        raise src.BaselineIncomplete("noch im Aufbau")

    fake = (src.Spec("ok1", "Ok", "A", ("XX",), ok_run), src.Spec("bad", "Bad", "A", ("YY",), boom),
            src.Spec("inc", "Inc", "B1", ("ZZ",), incomplete), src.Spec("plan", "Plan", "B2.2", ("DK",)),
            src.Spec("skip", "Skip", "C", ("GB",), ok_run))
    real = src.SPECS
    src.SPECS = fake
    try:
        ctx = src.Ctx(year=2026, cache_dir=Path(tempfile.gettempdir()) / "unused", log=lambda m: None)
        results = src.run_sources(ctx, [fake[0], fake[1], fake[2], fake[3]])
    finally:
        src.SPECS = real
    st = {r.key: r for r in results}
    assert [r.status for r in results] == ["ok", "failed", "building", "planned", "planned"]
    assert st["bad"].stations == {} and st["bad"].current == {} and "boom" in st["bad"].message
    assert st["skip"].message == "in diesem Lauf nicht ausgewählt" and st["plan"].message.startswith("Adapter noch nicht")
    assert st["ok1"].stations and not st["skip"].stations
    passed("Quellenlauf: Fehler/Aufbau/geplant sichtbar, kein Teilzustand, Länder stoppen sich nicht gegenseitig")


def test_run_knmi_integration() -> None:
    """Gesamter Quellenlauf Niederlande mit Netz-Platzhaltern: Baseline, Engine-Cache, aktuelle Daten, Metadaten, Aufbau-Status."""
    if not (have("update_knmi_netherlands_station_cache") and allsrc_or_none()):
        return skipped("Quellenlauf KNMI", "Modul fehlt")
    kn = importlib.import_module("update_knmi_netherlands_station_cache")
    # Use the real current module if installed, but replace its network entry point
    # for the duration of this offline integration test.
    cur_mod = importlib.import_module("update_knmi_netherlands_current")
    real_build_current = getattr(cur_mod, "build_current", None)
    s260, s280 = synth(1986, 2025, 61), synth(1986, 2025, 62)
    both = {"260": s260, "280": s280}
    year = 2026
    cur26 = {"260": synth(year, year, 63, gap=0, half_missing=0), "280": synth(year, year, 64, gap=0, half_missing=0)}
    calls = {"req": 0, "cur": 0}

    def fake_request(start: date, end: date) -> str:
        calls["req"] += 1
        return knmi_text(both, start, end)

    def fake_build_current(cache_dir, y):
        calls["cur"] += 1
        records = {}
        rows = [(stn, d, tn / 10.0, tx / 10.0) for stn, series in cur26.items() for d, (tx, tn) in sorted(series.items())
                if d <= date(year, 11, 20)]
        kn.consume_rows(records, rows)               # echter Adapterpfad wie im Lauf des laufenden Jahres (hook-empfindlich)
        inventory = kn.parse_station_metadata(knmi_text(both, date(2025, 1, 1), date(2025, 1, 2)))
        path = Path(cache_dir) / f"knmi_current_{y}.pkl.gz"
        kn.atomic_pickle_gzip(path, {"records": records, "inventory": inventory})
        return path

    real_req, real_start = kn.request_knmi, kn.START_YEAR
    kn.request_knmi, kn.START_YEAR = fake_request, 1986
    cur_mod.build_current = fake_build_current
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ctx = src.Ctx(year=year, cache_dir=Path(tmp), log=lambda m: None, _ghcn_all={})
            ctx.workers = 2
            spec = src.SPEC_BY_KEY["knmi_nl"]
            res = src.run_knmi(ctx, src.SourceResult(spec.key, spec.label, spec.stage, spec.countries))
            assert res.status == "ok", res.message
            assert sorted(res.stations) == ["KNMI:260", "KNMI:280"] and sorted(res.engines) == ["KNMI:260", "KNMI:280"]
            assert sorted(res.current) == ["KNMI:260", "KNMI:280"]
            assert res.stations["KNMI:260"].country_code == "NL" and abs(res.stations["KNMI:260"].lat - 52.0) < 0.5
            check_engine_against_series(res.engines["KNMI:260"], s260, step=29)
            assert res.current["KNMI:260"]["TMAX"]["07-01"][0] == cur26["260"][date(year, 7, 1)][0]
            # Das laufende Jahr entsteht mit unveränderten Adaptern: keine Reihen-Erfassung in der Current-Datei
            cur_file = kn.load_pickle_gzip(ctx.adapters_dir / f"knmi_current_{year}.pkl.gz")
            assert cur_file["records"] and all("_pk" not in rec for rec in cur_file["records"].values())
            n_req = calls["req"]
            # zweiter Lauf: Engine-Cache, keine Baseline-Abrufe
            res2 = src.run_knmi(ctx, src.SourceResult(spec.key, spec.label, spec.stage, spec.countries))
            assert res2.status == "ok" and calls["req"] == n_req and sorted(res2.engines) == sorted(res.engines)
            # Export aus dem Quellenlauf
            out = Path(tmp) / "map"
            index = emap.write_map(out, [res2], year, generated_at="x", log=lambda m: None)
            emap.validate_output(out)
            assert index["default_date"] == f"{year}-11-20"
            # Baseline im Aufbau (Laufzeitgrenze 0) -> Status "building" statt Ersatzquelle
            ctx_b = src.Ctx(year=year, cache_dir=Path(tmp) / "fresh", log=lambda m: None, _ghcn_all={}, max_runtime_minutes=0.0)
            real_specs = src.SPECS
            src.SPECS = (spec,)
            try:
                out_b = src.run_sources(ctx_b, [spec])
            finally:
                src.SPECS = real_specs
            assert out_b[0].status == "building" and "im Aufbau" in out_b[0].message and not out_b[0].stations
    finally:
        src.uninstall_hooks()
        kn.request_knmi, kn.START_YEAR = real_req, real_start
        if real_build_current is None:
            del cur_mod.build_current
        else:
            cur_mod.build_current = real_build_current
    passed("Quellenlauf Niederlande: Baseline -> Engine-Cache -> Export; Aufbau-Status statt Ersatzquelle")


def test_cli() -> None:
    import update_europe_anomaly_map as cli
    year = 2026
    results, fx = build_export_fixture(year)
    ok_res = results[0]

    def run_ok(ctx, res):
        for k in ("stations", "engines", "current", "status", "message", "notes"):
            setattr(res, k, getattr(ok_res, k))
        return res

    def run_bad(ctx, res):
        raise RuntimeError("Quelle nicht erreichbar")

    fake = (src.Spec("t_ok", "T ok", "A", ("XX",), run_ok), src.Spec("t_bad", "T bad", "A", ("NL",), run_bad),
            src.Spec("t_plan", "T plan", "B2.2", ("DK",)))
    real, real_by_key = src.SPECS, src.SPEC_BY_KEY
    src.SPECS, src.SPEC_BY_KEY = fake, {s.key: s for s in fake}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "m"
            args = ["--year", str(year), "--output", str(out), "--cache-dir", str(Path(tmp) / "c"), "--sources", "t_ok,t_bad", "--ghcn-handover", "none"]
            assert cli.main(args) == 0 and (out / "index.json").exists()                    # nicht strikt: Karte mit Lücken
            import json
            idx = json.loads((out / "index.json").read_text(encoding="utf-8"))
            assert {m["source"] for m in idx["missing"]} == {"t_bad", "t_plan"} and idx["complete"] is False
            out2 = Path(tmp) / "m2"
            assert cli.main(args[:3] + [str(out2)] + args[4:] + ["--strict"]) == 1 and (out2 / "index.json").exists()
            out3 = Path(tmp) / "m3"
            assert cli.main(["--year", str(year), "--output", str(out3), "--cache-dir", str(Path(tmp) / "c"), "--sources", "t_bad", "--ghcn-handover", "none"]) == 1
            assert not out3.exists()                                                         # nichts exportiert, wenn keine Quelle liefert
            assert cli.main(["--baseline-only", "--year", str(year), "--output", str(out3), "--cache-dir", str(Path(tmp) / "c"), "--sources", "t_ok", "--ghcn-handover", "none"]) == 0
            assert not out3.exists()
    finally:
        src.SPECS, src.SPEC_BY_KEY = real, real_by_key
    passed("Kommandozeile: Exit-Codes, --strict, nichts exportieren ohne Daten, --baseline-only")


# =========================================================================== Jahreswechsel für alle Quellen
def test_append_year_exact() -> None:
    for seed in (901, 902, 903):
        s = synth(1940, 2027, seed, gap=0.02, half_missing=0.02)
        base = src_finalize(upto(s, 2025))
        snap = pickle.dumps(base)
        days = [(d.month, d.day, tx, tn) for d, (tx, tn) in sorted(s.items()) if d.year == 2026]
        app = E.append_year(base, 2026, days)
        assert pickle.dumps(base) == snap                                                   # Eingabe unverändert
        finals_equal(app, src_finalize(upto(s, 2026)))                                      # bitgleich zum Neuaufbau
        app2 = E.append_year(app, 2027, [(d.month, d.day, tx, tn) for d, (tx, tn) in sorted(s.items()) if d.year == 2027])
        finals_equal(app2, src_finalize(s))                                                 # zwei Jahreswechsel in Folge
        assert E.last_record_year(base) <= 2025 and E.last_record_year(app2) == 2027
    for bad in ((2020, [(1, 1, 5, 1)]), (2026, [(1, 1, 5, 1), (1, 1, 6, 1)])):
        try:
            E.append_year(src_finalize(upto(s, 2019)), *bad)
            raise AssertionError("Referenzjahr bzw. Doppeltag muss abgelehnt werden")
        except ValueError:
            pass
    passed("Engine: abgeschlossenes Jahr anhängen ist bitgleich zum Neuaufbau (5 Referenzen, 4 Rekordrichtungen)")


def test_year_close_all_sources() -> None:
    s = synth(1945, 2029, 950, gap=0.01, half_missing=0.01)
    sids = [f"T:{i}" for i in range(1, 21)]                      # 20 Stationen: Vollständigkeit über die Abdeckung
    meta = {sid: fake_meta(sid) for sid in sids + ["NEU:1"]}
    state = {"builds": [], "first": {}, "last": {}, "fail_year": None, "building_until": 0}

    def window(year, first, last):
        return {"TMAX": {d.strftime("%m-%d"): (v[0], int(d.strftime("%Y%m%d"))) for d, v in s.items()
                         if d.year == year and first <= d <= last and v[0] is not None},
                "TMIN": {d.strftime("%m-%d"): (v[1], int(d.strftime("%Y%m%d"))) for d, v in s.items()
                         if d.year == year and first <= d <= last and v[1] is not None}}

    def runner(ctx, res):
        cached = src.load_engine_cache(ctx, res.key)
        if cached:
            engines = cached["engines"]
        else:
            if ctx.cutoff < state["building_until"]:
                raise src.BaselineIncomplete(f"Aufbau bis {ctx.cutoff}: Zwischenstand gespeichert")
            state["builds"].append((res.key, ctx.cutoff))
            fin = src_finalize(upto(s, ctx.cutoff))
            engines = {sid: fin for sid in sids}
            src.save_engine_cache(ctx, res.key, engines, {sid: meta[sid] for sid in sids}, ["Basis"])
        if ctx.baseline_only:
            return src._finish(res, ctx, engines, {sid: meta[sid] for sid in sids}, {}, [])
        if state["fail_year"] == ctx.year:
            raise RuntimeError("HTTP 503")
        first = state["first"].get(ctx.year, date(ctx.year, 1, 1))
        lasts = state["last"].get(ctx.year, date(ctx.year, 12, 31))
        lasts = lasts if isinstance(lasts, dict) else {"*": lasts}
        cur = {sid: window(ctx.year, first, lasts.get(sid, lasts["*"])) for sid in sids + ["NEU:1"]}
        return src._finish(res, ctx, engines, meta, cur, ["Lauf"])

    def through(day):
        return src_finalize({d: v for d, v in s.items() if d <= day})

    spec = src.Spec("tq", "Testquelle", "A", ("XX",), runner)
    real, p = src.SPECS, Patched()
    src.SPECS = (spec,)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            mk = lambda y, **kw: src.Ctx(year=y, cache_dir=Path(tmp), log=lambda m: None, **kw)
            # 0) Lauf Ende November 2026: Engine bis 2025 und Jahresvorrat 2026 bis 28.11.
            state["last"].update({2026: date(2026, 11, 28), 2027: date(2027, 1, 4)})
            assert src.run_sources(mk(2026), [spec])[0].status == "ok" and state["builds"] == [("tq", 2025)]
            store = src.load_year_store(mk(2026), "tq", 2026)
            assert set(store["stations"]) == set(sids) | {"NEU:1"} and store["fetches"] == 1
            src.save_engine_cache(mk(2024), "tq", {"T:1": {}}, {}, [])                      # alter Stand zum Aufräumen
            p.set(src, "_today", lambda: date(2027, 1, 5))
            # 1) Nur eine Station hat den 31.12. geliefert: nicht vollständig, vorläufig, ohne Neuaufbau
            state["last"][2026] = {"T:1": date(2026, 12, 31), "*": date(2026, 12, 20)}
            r = src.run_sources(mk(2027), [spec])[0]
            assert r.status == "ok" and state["builds"] == [("tq", 2025)], r.message
            c = src.read_engine_cache(mk(2027), "tq", 2026)["closing"]
            assert c["provisional"] and c["latest"] == "2026-12-31" and c["stations_appended"] == 20, c
            assert c["coverage"] == {"active_stations": 20, "tail_min_share": 0.05, "complete": False}, c["coverage"]
            assert any("vorläufig" in n and "1 Stationen ohne Vorgeschichte" in n for n in r.notes), r.notes
            assert src.engine_cache_path(mk(2027), "tq", 2023).exists()                       # vorläufig: nichts gelöscht
            # 1b) rollierende Datei: 1.-4.1. fallen heraus, T:1 endet jetzt früher, die anderen später.
            #     Früher galt "neueres Datum" als besser; jetzt verliert der Jahresvorrat keinen Wert.
            state["first"][2026] = date(2026, 1, 5)
            state["last"][2026] = date(2026, 12, 27)
            r = src.run_sources(mk(2027), [spec])[0]
            final = src.read_engine_cache(mk(2027), "tq", 2026)
            c = final["closing"]
            assert r.status == "ok" and c["provisional"] and c["latest"] == "2026-12-31" and c["values_retained"] > 0, c
            finals_equal(final["engines"]["T:1"], src_finalize(upto(s, 2026)))              # T:1 vollständig erhalten
            finals_equal(final["engines"]["T:2"], through(date(2026, 12, 27)))               # 1.-4.1. aus dem Vorrat
            assert any("aus früheren Abrufen derselben Quelle gehalten" in n for n in r.notes)
            # 2) alle aktiven Stationen liefern bis 31.12.: vollständig, endgültig, Vorrat und alte Stände aufgeräumt
            state["last"][2026] = date(2026, 12, 31)
            r = src.run_sources(mk(2027), [spec])[0]
            final = src.read_engine_cache(mk(2027), "tq", 2026)
            assert r.status == "ok" and not final["closing"]["provisional"] and state["builds"] == [("tq", 2025)]
            assert final["closing"]["coverage"]["complete"] and any("vollständig" in n for n in r.notes)
            for sid in ("T:1", "T:2", "T:20"):
                finals_equal(final["engines"][sid], src_finalize(upto(s, 2026)))
            assert set(final["engines"]) == set(sids)                                         # neue Station erst beim Neuaufbau
            assert not src.engine_cache_path(mk(2027), "tq", 2023).exists() and src.engine_cache_path(mk(2027), "tq", 2025).exists()
            assert not src.year_store_path(mk(2027), "tq", 2026).exists() and src.year_store_path(mk(2027), "tq", 2027).exists()
            assert sum(n.startswith("Jahr 2026 an den Engine-Stand") for n in final["notes"]) == 1
            r = src.run_sources(mk(2027), [spec])[0]                                          # danach: nichts mehr zu tun
            assert r.status == "ok" and not any(n.startswith("Jahr 2026") for n in r.notes)
            # 3) Frist abgelaufen: endgültig auch ohne 30./31.12.; Januar-Werte stammen aus dem Vorrat der Läufe 2027
            p.set(src, "_today", lambda: date(2028, 2, 5))
            state["first"][2027] = date(2027, 1, 5)                                         # 1.-4.1. nur noch im Vorrat
            state["last"].update({2027: date(2027, 12, 29), 2028: date(2028, 1, 3)})
            r = src.run_sources(mk(2028), [spec])[0]
            final = src.read_engine_cache(mk(2028), "tq", 2027)
            assert r.status == "ok" and not final["closing"]["provisional"] and any("nach Ablauf der Frist" in n for n in r.notes)
            finals_equal(final["engines"]["T:3"], through(date(2027, 12, 29)))
            # 4a) Abruf des alten Jahres scheitert, Vorrat vorhanden: vorläufiger Abschluss aus dem Vorrat, Hinweis
            state["fail_year"] = 2028
            r = src.run_sources(mk(2029), [spec])[0]
            c = src.read_engine_cache(mk(2029), "tq", 2028)["closing"]
            assert r.status == "ok" and c["provisional"] and c["latest"] == "2028-01-03" and "HTTP 503" in c["fetch_error"]
            assert any("Abruf im neuen Jahr gescheitert" in n for n in r.notes)
            # 4b) ohne Vorrat: Fehler, kein automatischer Neuaufbau
            src.engine_cache_path(mk(2029), "tq", 2028).unlink()
            src.year_store_path(mk(2029), "tq", 2028).unlink()
            r = src.run_sources(mk(2029), [spec])[0]
            assert r.status == "failed" and "Abruf des Jahres 2028" in r.message and "--force-baseline" in r.message
            assert ("tq", 2028) not in state["builds"] and src.read_engine_cache(mk(2029), "tq", 2028) is None
            # 5) --force-baseline: bewusster Neuaufbau wie bisher
            state["fail_year"] = None
            r = src.run_sources(mk(2029, force=frozenset({"tq"})), [spec])[0]
            assert r.status == "ok" and state["builds"][-1] == ("tq", 2028)
        # Frist: monatsweise veröffentlichende Quellen warten länger auf den Dezember
        assert src.close_deadline("tq", 2026) == date(2027, 2, 1) and src.close_deadline("imgw_pl", 2026) == date(2027, 3, 4)
        assert src.close_deadline("arso_si", 2026) == date(2027, 3, 4) and src.close_deadline("dwd_de", 2026) == date(2027, 2, 1)
        # Sicherheitsnetz: weniger Daten als der vorläufige Abschluss (Datum, Stationen, einzelne Tage)
        old = {"latest": "2026-12-31", "stations_appended": 20, "days_appended": 7300, "day_counts": [20] * 365 + [0]}
        assert src._regressed(old, "2026-12-31", [20] * 365 + [0], 20) is None
        assert "Datenstand" in src._regressed(old, "2026-12-30", [20] * 365 + [0], 20)
        assert "weniger Stationswerte" in src._regressed(old, "2026-12-31", [19] + [20] * 364 + [1], 20)
        assert "Stationen" in src._regressed(old, "2026-12-31", [20] * 365 + [0], 19)
        with tempfile.TemporaryDirectory() as tmp:
            # 6) Aufbau am Jahreswechsel unterbrochen: erst Vorjahresstand fertigstellen, dann anhängen
            mk = lambda y, **kw: src.Ctx(year=y, cache_dir=Path(tmp), log=lambda m: None, **kw)
            state.update(builds=[], first={}, last={2026: date(2026, 11, 28)}, building_until=2026)
            p.set(src, "_today", lambda: date(2027, 1, 5))
            assert src.run_sources(mk(2026), [spec])[0].status == "building"
            assert src.building_marker_path(mk(2026), "tq", 2025).exists()
            r = src.run_sources(mk(2027), [spec])[0]
            assert r.status == "building" and "Baseline bis 2025 im Aufbau" in r.message and state["builds"] == []
            assert not src.engine_cache_path(mk(2027), "tq", 2026).exists()                  # kein Neustart für 2026
            assert not src.building_marker_path(mk(2027), "tq", 2026).exists()               # Merker gilt weiter 2025
            state["building_until"] = 0
            state["last"][2026] = date(2026, 12, 31)
            r = src.run_sources(mk(2027), [spec])[0]
            assert r.status == "ok" and state["builds"] == [("tq", 2025)], (r.message, state["builds"])
            finals_equal(src.read_engine_cache(mk(2027), "tq", 2026)["engines"]["T:1"], src_finalize(upto(s, 2026)))
            assert not src.building_marker_path(mk(2027), "tq", 2025).exists()
        with tempfile.TemporaryDirectory() as tmp:
            # 6b) Spanien: Aufbau vor Einführung des Merkers begonnen -> erkannt an den Zwischenständen des Adapters
            ctx = src.Ctx(year=2027, cache_dir=Path(tmp), log=lambda m: None)
            aemet = importlib.import_module("update_aemet_spain_station_cache")
            assert not src.adapter_build_started(ctx, "aemet_es", 2025)
            path = aemet.progress_path(ctx.adapters_dir, 2025)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}", encoding="utf-8")
            assert src.adapter_build_started(ctx, "aemet_es", 2025) and not src.adapter_build_started(ctx, "aemet_es", 2026)
            es = src.Spec("aemet_es", "AEMET Test", "B2.1", ("ES",), runner)
            src.SPECS = (es,)
            state.update(builds=[], first={}, last={}, building_until=2026)
            r = src.run_sources(ctx, [es])[0]
            assert r.status == "building" and "Baseline bis 2025 im Aufbau" in r.message and state["builds"] == [], r.message
            assert src.building_marker_path(ctx, "aemet_es", 2025).exists()
        with tempfile.TemporaryDirectory() as tmp:
            # 7) Engine-Stand mehrere Jahre alt: kein stiller Neuaufbau, klare Meldung
            src.SPECS = (spec,)
            mk = lambda y, **kw: src.Ctx(year=y, cache_dir=Path(tmp), log=lambda m: None, **kw)
            src.save_engine_cache(mk(2025), "tq", {sid: src_finalize(upto(s, 2024)) for sid in sids[:1]}, {}, [])
            state.update(builds=[], building_until=0)
            r = src.run_sources(mk(2027), [spec])[0]
            assert r.status == "failed" and "Engine-Stand nur bis 2024" in r.message and state["builds"] == [], r.message
    finally:
        src.SPECS = real
        p.restore()
    passed("Jahreswechsel aller Quellen: Abdeckung statt Einzelstation, Jahresvorrat ohne Rückschritt, Frist, "
           "Abrufpanne, kein stiller Neuaufbau, unterbrochener Aufbau (auch ohne Merker)")


# ---- Adapter-Abhängigkeiten am Jahreswechsel
SOURCE_CURRENT_MODULES = {
    "aemet_es": "update_aemet_spain_current", "chmi_cz": "update_chmi_czechia_current",
    "knmi_nl": "update_knmi_netherlands_current", "rmi_be": "update_rmi_belgium_current",
    "meteoswiss_ch": "update_meteoswiss_switzerland_current", "dmi_dk": "update_dmi_denmark_current",
    "smhi_se": "update_smhi_sweden_current", "frost_no": "update_frost_norway_current", "fmi_fi": "update_fmi_finland_current",
    "hungaromet_hu": "update_hungaromet_hungary_current", "meteireann_ie": "update_met_eireann_ireland_current",
    "ilmateenistus_ee": "update_ilmateenistus_estonia_current", "arso_si": "update_arso_slovenia_current",
}


def _history_calls(module_name: str) -> set:
    """(Historienmodul, Funktion) aller Aufrufe eines Current-Adapters, die einen Stichtag year-1 übergeben."""
    import ast
    tree = ast.parse(Path(__file__).with_name(f"{module_name}.py").read_text(encoding="utf-8"))
    aliases = {a.asname or a.name: a.name for node in ast.walk(tree) if isinstance(node, ast.Import)
               for a in node.names if a.name.startswith("update_") and a.name.endswith("_station_cache")}

    def cutoff_like(expr) -> bool:
        if isinstance(expr, ast.Name):
            return expr.id in ("cutoff_year", "cutoff", "hist_cutoff")
        if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Sub) and isinstance(expr.right, ast.Constant) and expr.right.value == 1:
            return any(isinstance(n, ast.Name) and "year" in n.id for n in ast.walk(expr.left))
        return False

    calls = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name)
                and node.func.value.id in aliases):
            if any(cutoff_like(a) for a in list(node.args) + [k.value for k in node.keywords]):
                calls.add((aliases[node.func.value.id], node.func.attr))
    return calls


def test_adapter_history_inventory() -> None:
    # Jeder Current-Adapter, der Historie "bis year-1" liest, ist im Fallback erfasst, und zwar nur über erfasste Funktionen.
    found = {}
    for key, name in SOURCE_CURRENT_MODULES.items():
        calls = _history_calls(name)
        if calls:
            found[key] = calls
            mods = {m for m, _f in calls}
            assert mods == {src.HISTORY_MODULES.get(key)}, (key, mods)
            assert {f for _m, f in calls} <= set(src.HISTORY_FUNCS), (key, calls)
    assert set(found) == set(src.HISTORY_MODULES), (sorted(found), sorted(src.HISTORY_MODULES))
    assert len(found) == 10
    # Jeder Abruf eines Current-Adapters in den Quellenläufen liegt innerhalb von history_fallback(...)
    import ast
    tree = ast.parse(Path(__file__).with_name("europe_anomaly_sources.py").read_text(encoding="utf-8"))
    for fn in (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("run_") or
               isinstance(n, ast.FunctionDef) and n.name == "_run_compact_source"):
        guarded = set()
        for w in ast.walk(fn):
            if isinstance(w, ast.With) and any(isinstance(i.context_expr, ast.Call) and getattr(i.context_expr.func, "id", "") == "history_fallback"
                                               for i in w.items):
                guarded.update(id(n) for n in ast.walk(w))
        for c in ast.walk(fn):
            if not isinstance(c, ast.Call):
                continue
            name = c.func.attr if isinstance(c.func, ast.Attribute) else getattr(c.func, "id", "")
            direct = name == "build_current" and isinstance(c.func, ast.Attribute)
            compact = fn.name == "_run_compact_source" and name == "build_current"
            if (direct and fn.name in ("run_chmi", "run_aemet", "run_knmi", "run_belgium", "run_meteoswiss")) or compact:
                assert id(c) in guarded, (fn.name, c.lineno)
    passed("Adapter-Inventar: alle 10 Current-Adapter mit Historie 'bis year-1' erfasst und im Fallback aufgerufen")


def _minimal_adapter_baseline(mod, cutoff: int, inventory: dict = None) -> dict:
    codes = [str(c) for c in getattr(mod, "ACTIVE_STATION_CODES", ["06180"])]
    inventory = inventory or {c: {"name": f"Station {c}", "lat": 55.6, "lon": 12.6, "elevation_m": 5.0} for c in codes}
    return {"format_version": getattr(mod, "BASELINE_FORMAT_VERSION", getattr(mod, "FORMAT_VERSION", None)),
            "cutoff_year": cutoff, "complete": True, "records": {c: {} for c in codes}, "station_count": len(codes),
            "stations": {c: {"meta": {}} for c in codes}, "inventory": inventory}


def _write_gz_pickle(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wb") as f:
        pickle.dump(obj, f)


def test_adapter_history_fallback() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        ctx = src.Ctx(year=2027, cache_dir=Path(tmp), log=lambda m: None)
        for key, name in src.HISTORY_MODULES.items():
            hist = importlib.import_module(name)
            orig = {f: getattr(hist, f) for f in src.HISTORY_FUNCS if hasattr(hist, f)}
            path25 = Path(hist.baseline_path(ctx.adapters_dir, 2025))
            _write_gz_pickle(path25, _minimal_adapter_baseline(hist, 2025))
            assert src.adapter_history_cutoff(ctx, key, 2026) == 2025, key               # echte Prüffunktion des Adapters
            with src.history_fallback(ctx, key, 2027) as used:
                assert used == 2025, key
                assert Path(hist.baseline_path(ctx.adapters_dir, 2026)) == path25, key
                for v in ("valid_final", "valid_final_baseline", "valid_baseline"):
                    if hasattr(hist, v):
                        assert getattr(hist, v)(path25, 2026), (key, v)
                if hasattr(hist, "load_baseline"):
                    assert hist.load_baseline(ctx.adapters_dir, 2026)["cutoff_year"] == 2025, key
            assert all(getattr(hist, f) is fn for f, fn in orig.items()), key           # nach dem Abruf zurückgesetzt
            assert Path(hist.baseline_path(ctx.adapters_dir, 2026)) != path25
            with src.history_fallback(ctx, key, 2026) as used:                          # Baseline bis year-1 vorhanden
                assert used == 2025 and all(getattr(hist, f) is fn for f, fn in orig.items()), key
        # Current-Adapter mit eigener Ladefunktion: außerhalb des Fallbacks Fehler, innerhalb die Baseline bis 2025
        for key, cur_name, call in (("ilmateenistus_ee", "update_ilmateenistus_estonia_current", "load_baseline"),
                                    ("knmi_nl", "update_knmi_netherlands_current", "load_historical")):
            cur = importlib.import_module(cur_name)
            try:
                getattr(cur, call)(ctx.adapters_dir, 2027)
                raise AssertionError(f"{cur_name}: ohne Fallback hätte die Baseline bis 2026 fehlen müssen")
            except RuntimeError:
                pass
            with src.history_fallback(ctx, key, 2027):
                assert getattr(cur, call)(ctx.adapters_dir, 2027)["cutoff_year"] == 2025
    passed("Adapter-Historie: alle 10 echten Baseline-Module lesen im Jahr nach dem Abschluss die Baseline bis 2025, danach zurückgesetzt")


def test_dmi_current_after_year_close() -> None:
    # Echter DMI-Quellenlauf und echter Current-Adapter am 5.1.2027: Engine bis 2026 aus dem Jahresabschluss,
    # Adapter-Baseline nur bis 2025, nur die beiden Netzabrufe sind ersetzt. Kein Neuaufbau.
    dmi = importlib.import_module("update_dmi_denmark_station_cache")
    cur = importlib.import_module("update_dmi_denmark_current")
    s = synth(1950, 2027, 61, gap=0.0, half_missing=0.0)

    class Jan2027(date):
        @classmethod
        def today(cls):
            return date(2027, 1, 5)

    rows = [("06180", d, s[d][1] / 10, s[d][0] / 10) for d in sorted(s) if d.year == 2027 and d <= date(2027, 1, 4)]
    p = Patched()
    p.set(cur, "date", Jan2027)
    p.set(dmi, "fetch_dmi_inventory", lambda: {})                       # Live-Inventar leer: Metadaten aus der Baseline bis 2025
    p.set(dmi, "climate_year_rows", lambda year, inventory: [r for r in rows if r[1].year == year])
    p.set(dmi, "build_baseline", lambda *a, **k: (_ for _ in ()).throw(AssertionError("kein Neuaufbau erwartet")))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ctx = src.Ctx(year=2027, cache_dir=Path(tmp), log=lambda m: None)
            ctx._ghcn_all = {}
            _write_gz_pickle(Path(dmi.baseline_path(ctx.adapters_dir, 2025)), _minimal_adapter_baseline(
                dmi, 2025, {"06180": {"name": "Kastrup", "lat": 55.61, "lon": 12.65, "elevation_m": 5.0}}))
            meta = fake_meta("DMI:06180", "DK")
            src.save_engine_cache(ctx, "dmi_dk", {"DMI:06180": src_finalize(upto(s, 2026))}, {"DMI:06180": meta}, [],
                                  closing={"year": 2026, "provisional": False})
            try:
                cur.build_current(ctx.adapters_dir, 2027)                     # ohne Fallback: Baseline bis 2026 fehlt
                raise AssertionError("DMI-Current hätte ohne Fallback scheitern müssen")
            except (RuntimeError, FileNotFoundError, OSError):
                pass
            res = src.run_dmi(ctx, src.SourceResult("dmi_dk", "DMI", "B2.2", ("DK",)))
            assert res.status == "ok", res.message
            assert set(res.current) == {"DMI:06180"} and len(res.current["DMI:06180"]["TMAX"]) == 4
            assert all(v[1] // 10000 == 2027 for v in res.current["DMI:06180"]["TMAX"].values())
            assert set(res.engines) == {"DMI:06180"}
    finally:
        p.restore()
        src.uninstall_hooks()
    passed("DMI am 5.1.2027: echter Quellenlauf mit Engine bis 2026 und Adapter-Baseline bis 2025, ohne Neuaufbau")


def test_year_change_simulation() -> None:
    # Probe-Jahreswechsel im Dezember: Abschluss vorläufig, Historien-Fallback geprüft, Probleme führen zu Exit-Code 1.
    sim = importlib.import_module("simulate_europe_anomaly_year_change")
    knmi = importlib.import_module("update_knmi_netherlands_station_cache")
    s = synth(1950, 2026, 77, gap=0.0, half_missing=0.0)
    builds = []

    def runner_for(prefix, fail=False):
        def runner(ctx, res):
            cached = src.load_engine_cache(ctx, res.key)
            if not cached:
                builds.append((res.key, ctx.cutoff))
                raise AssertionError("kein Neuaufbau in der Simulation")
            if fail:
                raise RuntimeError("HTTP 500")
            sid = f"{prefix}:06180"
            cur = {sid: current_from_series(s, ctx.year, date(ctx.year, 12, 27))}
            return src._finish(res, ctx, cached["engines"], {sid: fake_meta(sid)}, cur, [])
        return runner

    specs = [src.Spec("knmi_nl", "KNMI Test", "B2.1", ("NL",), runner_for("KNMI")),
             src.Spec("tq_bad", "Kaputt", "A", ("XX",), runner_for("BAD", fail=True)),
             src.Spec("aemet_es", "AEMET Test", "B2.1", ("ES",), runner_for("AEMET")),
             src.Spec("tq_new", "Neu", "B2.3", ("YY",), runner_for("NEU")),
             src.Spec("tq_kt", "Ohne Kenntage", "B2.3", ("ZZ",), runner_for("KT"))]
    p = Patched()
    p.set(src, "_today", lambda: date(2027, 1, 5))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ctx = src.Ctx(year=2027, cache_dir=Path(tmp), log=lambda m: None)
            fin = src_finalize(upto(s, 2025))
            for key, prefix in (("knmi_nl", "KNMI"), ("tq_bad", "BAD"), ("tq_kt", "KT")):
                src.save_engine_cache(src.Ctx(year=2026, cache_dir=Path(tmp)), key, {f"{prefix}:06180": fin}, {}, [])
            kt = importlib.import_module("europe_kenntage_history")
            kt.atomic_pickle(kt.cache_path(ctx, "knmi_nl", 2025), {"cutoff": 2025, "indicators": kt.INDICATORS,
                             "stations": {"KNMI:06180": {}}, "provisional": []})      # tq_kt: keine Kenntage-Historie
            _write_gz_pickle(Path(knmi.baseline_path(ctx.adapters_dir, 2025)), _minimal_adapter_baseline(knmi, 2025))
            aemet = importlib.import_module("update_aemet_spain_station_cache")
            aemet.progress_path(ctx.adapters_dir, 2025).write_text("{}", encoding="utf-8")      # Spanien-Aufbau läuft
            report = sim.simulate(ctx, specs, log=lambda m: None)
            by = {e["key"]: e for e in report["sources"]}
            k = by["knmi_nl"]
            assert k["verdict"] == "ok" and k["close"]["provisional"] and k["close"]["latest"] == "2026-12-27", k
            assert k["history"] == {"status": "ok", "baseline_cutoff": 2025, "fallback": True, "engine_stations": 1,
                                    "engine_stations_known": 1.0, "file": knmi.baseline_path(ctx.adapters_dir, 2025).name}, k["history"]
            assert by["tq_bad"]["verdict"] == "problem" and "HTTP 500" in by["tq_bad"]["close"]["detail"]
            assert by["aemet_es"]["verdict"] == "info" and "fortgesetzt" in by["aemet_es"]["close"]["detail"]
            assert by["tq_new"]["verdict"] == "info" and "noch nicht aufgebaut" in by["tq_new"]["close"]["detail"]
            assert k["engine"]["status"] == "ok" and k["engine"]["stations_with_year"] == 1 and k["engine"]["records_changed"] > 0
            assert k["kenntage"] == {"status": "ok", "stations": 1, "stations_with_year": 1, "provisional": True}, k["kenntage"]
            q = by["tq_kt"]
            assert q["verdict"] == "problem" and q["engine"]["status"] == "ok" and "Kenntage-Historie bis 2026 fehlt" in q["kenntage"]["detail"]
            assert report["problems"] == ["tq_bad", "tq_kt"] and builds == []
            report["sim_date"] = "2027-01-05"
            md = sim.markdown(report)
            assert "KNMI Test | vorläufig | 2026-12-27" in md and "Baseline bis 2025 (Fallback), 100%" in md
            assert "| 1 von 1 Stationen | ✅ |" in md and "Handlungsbedarf bei tq_bad, tq_kt" in md

            # Invarianten am Engine-Stand: echte Anhänge bestehen, jede Verletzung wird gemeldet
            closed = src.read_engine_cache(ctx, "knmi_nl", 2026)["engines"]
            good = sim.check_engine_rollover({"KNMI:06180": fin}, closed, 2026)
            assert good["status"] == "ok" and good["records_changed"] > 0, good
            def mutated(fn):
                e = copy.deepcopy(closed)
                fn(e["KNMI:06180"])
                return sim.check_engine_rollover({"KNMI:06180": fin}, e, 2026)
            def shift_normal(e): e["TMAX"]["nrm"][E.DEFAULT_REF_INDEX][100] += 1
            def old_year_record(e): e["TMIN"]["lo"][1][5] = 20140106; e["TMIN"]["lo"][0][5] -= 50; e["TMIN"]["lo"][2][5] = 1
            def weaker_record(e): e["TMAX"]["hi"][0][7] = fin["TMAX"]["hi"][0][7] - 10
            def two_years(e): e["TMEAN"]["n"][3] += 2
            for fn, word in ((shift_normal, "Referenzwerte verändert"), (old_year_record, "Rekord"),
                             (weaker_record, "Rekord"), (two_years, "Messjahre")):
                r = mutated(fn)
                assert r["status"] == "problem" and word in r["detail"], (fn.__name__, r)
            assert "1 Stationen verloren" in sim.check_engine_rollover({"KNMI:06180": fin, "KNMI:1": fin}, closed, 2026)["detail"]

            # Standardauswahl: genau die veröffentlichten Quellen, inklusive freigegebener Stufe C
            pub = [x.key for x in sim.resolve_specs(["published"])]
            assert {"anm_ro", "vedur_is"} <= set(pub) and "meteolux_lu" not in pub and "metoffice_uk" not in pub, pub
            assert set(pub) >= {x.key for x in src.select_specs(["A", "B1", "B2.1", "B2.2", "B2.3"])}
            idx = Path(tmp) / "index.json"
            idx.write_text(json.dumps({"sources": [{"key": "anm_ro", "status": "ok", "stations": 160},
                                                   {"key": "gibt_es_nicht", "status": "ok", "stations": 3},
                                                   {"key": "geplant", "status": "planned", "stations": 0}]}), encoding="utf-8")
            assert sim.unsimulated_published(sim.resolve_specs(["published"]), idx) == ["gibt_es_nicht"]
            assert sim.unsimulated_published(src.select_specs(["A"]), idx) == ["anm_ro", "gibt_es_nicht"]
            assert sim.default_sim_date(date(2026, 12, 3)) == date(2027, 1, 5)
    finally:
        p.restore()
        src.uninstall_hooks()
    passed("Probe-Jahreswechsel: vorläufiger Abschluss, Historien-Fallback, Referenzwerte/Rekorde, Kenntage, alle veröffentlichten Quellen")


# =========================================================================== Stufe C: Luxemburg, Vereinigtes Königreich
def meteolux_csv(series: dict) -> str:
    lines = ["DATE,DXT (°C),DNT (°C),DRR06_06 (mm),DINS (Hours)"]
    for d in sorted(series):
        tx, tn = series[d]
        f = lambda v: "" if v is None else f"{v / 10:.1f}"
        lines.append(f"{d:%d.%m.%Y},{f(tx)},{f(tn)},0,0")
    return "\n".join(lines) + "\n"


def finals_equal(a: dict, b: dict) -> None:
    """Zwei Engine-Endstände: Klimamittel aller fünf Referenzen, Messjahre und alle vier Rekordrichtungen identisch."""
    for name in ("TMAX", "TMIN", "TMEAN"):
        for p in range(366):
            assert E.observed_years_at(a[name], p) == E.observed_years_at(b[name], p), (name, p)
            for ri in range(len(E.REFERENCES)):
                assert E.normal_hundredths(a[name], ri, p) == E.normal_hundredths(b[name], ri, p), (name, ri, p)
            if name != "TMEAN":
                for which in ("hi", "lo"):
                    assert E.record_at(a[name], which, p) == E.record_at(b[name], which, p), (name, which, p)


class Patched:
    """Attribute für die Dauer eines Tests ersetzen und sicher zurücksetzen."""
    def __init__(self):
        self.saved = []

    def set(self, obj, name, value):
        self.saved.append((obj, name, getattr(obj, name)))
        setattr(obj, name, value)

    def restore(self):
        for obj, name, value in reversed(self.saved):
            setattr(obj, name, value)
        self.saved.clear()


def test_stage_c_history() -> None:
    import europe_anomaly_stage_c as sc
    calls = {"full": 0, "close": []}
    ser_for = lambda y0, y1: {"S:1": (lambda s: (s, [s.add(y, 1, 1, 10 * y % 300, 0) for y in range(y0, y1 + 1)])[0])(E.Series())}

    def full(target):
        calls["full"] += 1
        return sc.new_history(target, ser_for(1950, target), {}, {})

    def close(year, hist):
        calls["close"].append(year)
        if year == 2028:
            raise src.BaselineIncomplete("2028 noch nicht veröffentlicht")
        return {"series": {"S:1": ser_for(year - 3, year)["S:1"]}, "info": {"note": "x"}}   # Vorjahre im Abschluss werden ignoriert

    with tempfile.TemporaryDirectory() as tmp:
        mk = lambda y, force=frozenset(): src.Ctx(year=y, cache_dir=Path(tmp), log=lambda m: None, force=force)
        h = sc.ensure_history(mk(2026), "k", build_full=full, close_year=close)
        assert calls == {"full": 1, "close": []} and h["through"] == 2025
        h = sc.ensure_history(mk(2026), "k", build_full=full, close_year=close)            # vorhanden: nichts neu
        assert calls["full"] == 1
        h = sc.ensure_history(mk(2028), "k", build_full=full, close_year=close)            # zwei Jahreswechsel nachtragen
        assert calls == {"full": 1, "close": [2026, 2027]} and h["through"] == 2027 and sorted(h["closed"]) == [2026, 2027]
        assert sorted(h["series"]["S:1"].y) == list(range(1950, 2028))
        assert sc.load_history(mk(2027), "k", 2026)["through"] == 2026                      # jeder Schritt gespeichert
        try:
            sc.ensure_history(mk(2029), "k", build_full=full, close_year=close)
            raise AssertionError("unvollständiges Jahr darf nicht abgeschlossen werden")
        except src.BaselineIncomplete:
            pass
        assert sc.load_history(mk(2029), "k", 2028) is None and calls["full"] == 1
        sc.ensure_history(mk(2026, frozenset({"k"})), "k", build_full=full, close_year=close)
        assert calls["full"] == 2                                                            # --force-baseline baut neu
        far = src.Ctx(year=2026 + sc.MAX_CLOSE_YEARS + 2, cache_dir=Path(tmp) / "x", log=lambda m: None)
        sc.save_history(far, "k", sc.new_history(2020, ser_for(1950, 2020), {}, {}))
        sc.ensure_history(far, "k", build_full=full, close_year=close)
        assert calls["full"] == 3                                                            # zu alter Stand: Neuaufbau
    passed("Stufe C: Historie mit Jahresabschluss (inkrementell, gespeichert je Jahr, unvollständiges Jahr bleibt offen)")


def test_meteolux() -> None:
    import europe_anomaly_stage_c as sc
    lu = importlib.import_module("update_meteolux_luxembourg_daily")
    lu.self_test()
    series = {d: v for d, v in synth(1947, 2026, 501, gap=0.003, half_missing=0.003).items() if d <= date(2026, 10, 31)}
    data = {"text": meteolux_csv(series)}
    ghcn_meta = core.StationMeta("LU000006590", 49.6167, 6.2167, 376.0, "LUXEMBOURG AIRPORT", "LU", "Luxembourg", "GHCN", "x")
    ghcn_cur = {"LU000006590": current_from_series(series, 2026, date(2026, 11, 20))}
    ghcn_cur["LU000006590"]["TMAX"]["11-20"] = (55, 20261120)                                 # GHCN ist aktueller
    p = Patched()
    p.set(lu, "download_csv", lambda: (data["text"], {"url": "https://example.invalid/lu.csv", "last_modified": "2026-11-09"}))
    p.set(lu, "utc_today", lambda: date(2026, 11, 29))
    p.set(sc, "fetch_ghcn_current", lambda ctx, codes: ({"LU000006590": ghcn_meta}, ghcn_cur))
    logs: list = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            spec = src.SPEC_BY_KEY["meteolux_lu"]
            ctx = src.Ctx(year=2026, cache_dir=Path(tmp), log=logs.append)
            results = src.run_sources(ctx, [spec])
            assert "meteolux_lu" not in {r.key for r in results}                              # Prüfmodus: weder Quelle noch "fehlt"
            assert all(r.key != "meteolux_lu" for r in results) and len(ctx.shadow) == 1
            res = ctx.shadow[0]
            assert res.status == "ok", res.message
            sid = "METEOLUX:06590"
            assert set(res.stations) == {sid} and res.stations[sid].country_code == "LU"
            check_engine_against_series(res.engines[sid], upto(series, 2025), step=17)
            for ri in range(len(E.REFERENCES)):
                check_engine_against_series(res.engines[sid], upto(series, 2025), ri, step=61)
            assert res.current[sid] == current_from_series(series, 2026, date(2026, 12, 31))
            rep = ctx.stage_c_report["sources"][0]
            pair = rep["ghcn_comparison"]["pairs"][0]
            assert pair["ghcn"] == "LU000006590" and pair["match"] == "WMO" and pair["distance_km"] > 2.0
            assert pair["tmax"]["share_within_0_1"] == 1.0 and pair["tmax"]["only_ghcn"] == 1
            assert rep["ready_for_handover"] and "2026-10-31" in rep["timeliness_warning"]
            # Freigabe: Quelle wird exportiert, GHCN gibt LU ab
            live = src.Ctx(year=2026, cache_dir=Path(tmp), log=lambda m: None, ghcn_handover=frozenset({"LU"}))
            assert "meteolux_lu" in [s.key for s in src.select_specs(None, live.ghcn_handover)]
            assert "metoffice_uk" not in [s.key for s in src.select_specs(None, live.ghcn_handover)]
            out = src.run_sources(live, [spec])
            assert {r.key: r.status for r in out}["meteolux_lu"] == "ok" and not live.shadow
            assert "metoffice_uk" not in {r.key for r in out}                                 # UK bleibt im Prüfmodus (nicht ausgewählt)
            allg = {"A": ghcn_meta, "B": core.StationMeta("UK000003772", 51.5, -0.4, 25.0, "HEATHROW", "UK", "UK", "GHCN", "x")}
            assert set(src.ghcn_rest_stations(allg, {"LU"})) == {"B"} and set(src.ghcn_rest_stations(allg)) == {"A", "B"}
            assert "An nationale Quellen übergeben: LU" in src.ghcn_rest_note({"LU"})
            assert all(c in src.ghcn_rest_note(()) for c in ("GB", "IS", "LU", "PT", "RO"))
            # Jahreswechsel (allgemeiner Jahresabschluss): 2026 vorläufig anhängen, nach Lieferung des 31.12. endgültig
            p.set(lu, "utc_today", lambda: date(2027, 2, 10))
            p.set(src, "_today", lambda: date(2027, 1, 5))
            y27 = src.Ctx(year=2027, cache_dir=Path(tmp), log=logs.append, ghcn_handover=frozenset({"LU"}))
            first = {r.key: r for r in src.run_sources(y27, [spec])}["meteolux_lu"]
            assert first.status == "failed" and "keine Tageswerte für 2027" in first.message       # 2027 noch nicht geliefert
            prov = src.read_engine_cache(y27, "meteolux_lu", 2026)
            assert prov["closing"]["provisional"] and prov["closing"]["latest"] == "2026-10-31"
            finals_equal(prov["engines"][sid], src_finalize(upto(series, 2026)))                    # Jan–Okt 2026 angehängt
            more = synth(2026, 2027, 502, gap=0.0, half_missing=0.0)
            series.update({d: v for d, v in more.items() if date(2026, 11, 1) <= d <= date(2027, 1, 31)})
            data["text"] = meteolux_csv(series)
            logs.clear()
            res27 = {r.key: r for r in src.run_sources(y27, [spec])}["meteolux_lu"]
            assert res27.status == "ok", res27.message
            assert any("hänge 2026 an den Engine-Stand bis 2025" in m for m in logs)          # kein Neuaufbau, nur 2026 angehängt
            assert not src.read_engine_cache(y27, "meteolux_lu", 2026)["closing"]["provisional"]
            assert any(n.startswith("Jahr 2026 an den Engine-Stand bis 2025 angehängt") for n in res27.notes)
            finals_equal(res27.engines[sid], src_finalize(upto(series, 2026)))
            assert set(res27.current[sid]["TMAX"]) == {d.strftime("%m-%d") for d in series if d.year == 2027 and series[d][0] is not None}
    finally:
        p.restore()
    passed("Stufe C · MeteoLux: Prüfmodus ohne Export, GHCN-Vergleich, Freigabe, 5 Referenzen, Jahreswechsel inkrementell")


def test_uk_overlap() -> None:
    import europe_anomaly_stage_c as sc
    s = synth(2025, 2025, 601, gap=0.0, half_missing=0.0)
    mk = lambda f: (lambda ser: ([ser.add(d.year, d.month, d.day, *f(d, v)) for d, v in s.items()], ser)[1])(E.Series())
    midas = mk(lambda d, v: v)
    same = sc.overlap_check(midas, mk(lambda d, v: v), 2025)
    assert same["accepted"] and same["tmax"]["share_within_0_1"] == 1.0 and same["tmax"]["best_lag"] == 0
    shifted = E.Series()
    for d, (tx, tn) in s.items():
        e = d + dt.timedelta(days=1)
        if e.year == 2025:
            shifted.add(e.year, e.month, e.day, tx, tn)
    lag = sc.overlap_check(midas, shifted, 2025)
    assert not lag["accepted"] and lag["tmax"]["best_lag"] == 1 and any("Versatz" in r for r in lag["reasons"])
    noisy = sc.overlap_check(midas, mk(lambda d, v: (v[0] + (3 if d.day % 4 == 0 else 0), v[1])), 2025)
    assert not noisy["accepted"] and any("innerhalb" in r for r in noisy["reasons"])
    short = E.Series()
    for d, (tx, tn) in s.items():
        if d.month <= 3:
            short.add(d.year, d.month, d.day, tx, tn)
    few = sc.overlap_check(midas, short, 2025)
    assert not few["accepted"] and any("gemeinsame Tage" in r for r in few["reasons"])
    assert not sc.overlap_check(midas, None, 2025)["accepted"]
    passed("Stufe C · UK-Überlappungstest: gleich -> angenommen; Datumsversatz, Abweichungen, zu kurze Überlappung -> abgelehnt")


def test_metoffice_uk() -> None:
    import europe_anomaly_stage_c as sc
    if not allsrc_or_none():
        return skipped("Stufe C · UK", "update_europe_station_records_all_sources fehlt")
    hist = importlib.import_module("update_metoffice_uk_midas_station_cache")
    ecad = importlib.import_module("update_metoffice_uk_ecad_current")
    probe = importlib.import_module("test_ecad_uk_2026")
    keys = ("00001_heathrow", "00002_shiftville")
    hist_series = {k: synth(1951, 2025, 700 + i, gap=0.01) for i, k in enumerate(keys)}
    ecad_series = {k: synth(2025, 2027, 710 + i, gap=0.0, half_missing=0.0) for i, k in enumerate(keys)}
    ecad_series[keys[0]].update({d: v for d, v in hist_series[keys[0]].items() if d.year == 2025})   # Station 1: identisch zu MIDAS
    ecad_series[keys[1]].update({d + dt.timedelta(days=1): v for d, v in hist_series[keys[1]].items()
                                 if d.year == 2025 and (d + dt.timedelta(days=1)).year == 2025})    # Station 2: ein Tag Versatz
    state = {"midas_builds": 0, "allow_midas": True, "last_date": {}}

    def fake_build_baseline(cache_dir, cutoff_year, *, force, workers, max_runtime_minutes):
        assert state["allow_midas"], "MIDAS darf beim Jahreswechsel nicht neu gebaut werden"
        state["midas_builds"] += 1
        records, details = {}, {}
        for i, k in enumerate(keys):
            rec = hist.empty_record()
            for d, (tx, tn) in sorted(hist_series[k].items()):
                if d.year <= cutoff_year:
                    hist.consume_day(rec, d, None if tn is None else tn / 10, None if tx is None else tx / 10, ["TEST"])
            records[k] = rec
            details[k] = {"name": k.split("_", 1)[1].title(), "dataset_metadata": {
                "station_latitude": str(51.5 + i), "station_longitude": str(-0.4 - i), "station_elevation": "25"}}
        path = hist.baseline_path(cache_dir, cutoff_year)
        hist.atomic_pickle_gzip(path, {"format_version": hist.FORMAT_VERSION, "cutoff_year": cutoff_year, "complete": True,
                                       "records": records, "station_details": details, "dataset_version": hist.DATASET_VERSION})
        return path

    def fake_build_current(cache_dir):
        year = ecad.YEAR
        assert Path(probe.MIDAS_CACHE).exists() and probe.YEAR_START == year * 10000 + 101
        last = state["last_date"].get(year, f"{year}-12-31")
        records, details = {}, {}
        for i, k in enumerate(keys):
            rec = hist.empty_record()
            for d, (tx, tn) in sorted(ecad_series[k].items()):
                if d.year == year and d.isoformat() <= last:
                    hist.consume_day(rec, d, None if tn is None else tn / 10, None if tx is None else tx / 10, ["ECAD"])
            records[k] = rec
            details[k] = {"eca_staid": 100 + i, "crosswalk": {"matched": True, "method": "COORD_STRICT", "distance_km": 0.1}}
        out = Path(cache_dir) / ecad.OUTPUT_NAME
        ecad.atomic_pickle_gzip(out, {"complete": True, "year": year, "records": records, "station_details": details,
                                      "last_date": last})
        return out

    heathrow = core.StationMeta("UK000003772", 51.5, -0.4, 25.0, "HEATHROW", "UK", "UK", "GHCN", "x")
    p = Patched()
    p.set(hist, "build_baseline", fake_build_baseline)
    p.set(ecad, "build_current", fake_build_current)
    p.set(hist, "DATASET_VERSION", "202607")
    p.set(sc, "fetch_ghcn_current", lambda ctx, codes: ({"UK000003772": heathrow},
                                                        {"UK000003772": current_from_series(ecad_series[keys[0]], ctx.year, date(ctx.year, 12, 31))}))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            spec = src.SPEC_BY_KEY["metoffice_uk"]
            ctx = src.Ctx(year=2026, cache_dir=Path(tmp), log=lambda m: None)
            state["last_date"][2026] = "2026-11-28"                                         # realistischer Lauf Ende November
            src.run_sources(ctx, [spec])
            res = ctx.shadow[0]
            assert res.status == "ok", res.message
            s1, s2 = (f"MIDAS:{k}" for k in keys)
            assert set(res.engines) == {s1, s2} and set(res.current) == {s1}                 # Station 2 ohne bestandenen Test
            assert res.stations[s1].country_code == "UK" and res.stations[s1].elev == 25.0
            check_engine_against_series(res.engines[s1], hist_series[keys[0]], step=37)
            assert res.current[s1] == current_from_series(ecad_series[keys[0]], 2026, date(2026, 11, 28))
            assert src.load_year_store(ctx, "metoffice_uk", 2026)["stations"].keys() == {s1}   # Jahresvorrat mitgeschrieben
            val = json.loads(sc.uk_validation_path(ctx, 2025).read_text(encoding="utf-8"))
            assert val["accepted"] == [keys[0]] and val["stations"][keys[1]]["tmax"]["best_lag"] == 1
            assert ecad.YEAR == 2026 and str(probe.MIDAS_CACHE).endswith("through_2025_v1.pkl.gz")  # Konstanten zurückgesetzt
            assert any("1 ohne bestandenen Test" in n for n in res.notes)
            pair = ctx.stage_c_report["sources"][0]["ghcn_comparison"]["pairs"][0]
            assert pair["ghcn"] == "UK000003772" and pair["match"] == "Entfernung" and pair["tmax"]["share_within_0_1"] == 1.0
            # Jahreswechsel 2027: MIDAS bleibt bei 2025, 2026 kommt als Abschlussjahr aus ECA&D (nur geprüfte Station)
            state["allow_midas"] = False
            state["last_date"][2026] = "2026-12-20"
            p.set(src, "_today", lambda: date(2027, 1, 5))
            y27 = src.Ctx(year=2027, cache_dir=Path(tmp), log=lambda m: None)
            src.run_sources(y27, [spec])
            assert y27.shadow[0].status == "ok", y27.shadow[0].message
            assert src.read_engine_cache(y27, "metoffice_uk", 2026)["closing"]["provisional"]    # 31.12. fehlt noch
            del state["last_date"][2026]
            src.run_sources(y27, [spec])
            r27 = y27.shadow[0]
            assert r27.status == "ok", r27.message
            assert state["midas_builds"] == 1                                                # MIDAS nur einmal gebaut
            assert not src.read_engine_cache(y27, "metoffice_uk", 2026)["closing"]["provisional"]
            expect = dict(hist_series[keys[0]])
            expect.update({d: v for d, v in ecad_series[keys[0]].items() if d.year == 2026})
            finals_equal(r27.engines[s1], src_finalize(expect))
            check_engine_against_series(r27.engines[s2], hist_series[keys[1]], step=73)    # ungeprüfte Station: keine ECA&D-Jahre
            assert set(r27.current) == {s1} and all(v[1] // 10000 == 2027 for v in r27.current[s1]["TMAX"].values())
            assert any(n.startswith("Jahr 2026 an den Engine-Stand bis 2025 angehängt (1 Stationen") for n in r27.notes)
    finally:
        p.restore()
        src.uninstall_hooks()
    passed("Stufe C · UK: MIDAS-Historie + ECA&D nur nach Überlappungstest, Konstanten zurückgesetzt, Jahreswechsel ohne MIDAS-Neuaufbau")


def test_stage_c_cli() -> None:
    import europe_anomaly_stage_c as sc
    import update_europe_anomaly_map as cli
    lu = importlib.import_module("update_meteolux_luxembourg_daily")
    series = {d: v for d, v in synth(1960, 2026, 801, gap=0.0, half_missing=0.0).items() if d <= date(2026, 10, 31)}
    ghcn_meta = core.StationMeta("LU000006590", 49.6167, 6.2167, 376.0, "LUXEMBOURG AIRPORT", "LU", "Luxembourg", "GHCN", "x")
    p = Patched()
    p.set(lu, "download_csv", lambda: (meteolux_csv(series), {"url": "https://example.invalid/lu.csv", "last_modified": "2026-11-09"}))
    p.set(lu, "utc_today", lambda: date(2026, 11, 29))
    p.set(sc, "fetch_ghcn_current", lambda ctx, codes: ({"LU000006590": ghcn_meta},
                                                        {"LU000006590": current_from_series(series, 2026, date(2026, 12, 31))}))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            base = ["--year", "2026", "--cache-dir", str(Path(tmp) / "c"), "--sources", "meteolux_lu"]
            assert cli.main(base + ["--output", str(Path(tmp) / "m1"), "--ghcn-handover", "none"]) == 0
            assert not (Path(tmp) / "m1").exists()                                           # reiner Prüflauf: kein Export
            report = json.loads((Path(tmp) / "c" / "stage_c" / "pruefbericht.json").read_text(encoding="utf-8"))
            assert report["sources"][0]["key"] == "meteolux_lu" and report["sources"][0]["ready_for_handover"]
            assert cli.main(base + ["--output", str(Path(tmp) / "m2"), "--ghcn-handover", "LU"]) == 0
            idx = json.loads((Path(tmp) / "m2" / "index.json").read_text(encoding="utf-8"))
            by = {s["key"]: s for s in idx["sources"]}
            assert by["meteolux_lu"]["status"] == "ok" and by["meteolux_lu"]["stations"] == 1
            assert "metoffice_uk" not in by and "metoffice_uk" not in {m["source"] for m in idx["missing"]}
            try:
                cli.main(base + ["--output", str(Path(tmp) / "m3"), "--ghcn-handover", "XX"])
                raise AssertionError("unbekannter Code muss abgelehnt werden")
            except SystemExit:
                pass
            hf = Path(tmp) / "h.json"
            hf.write_text(json.dumps({"countries": {"LU": {"source": "meteolux_lu"}}}), encoding="utf-8")
            assert sc.load_handover(hf) == frozenset({"LU"})
            hf.write_text(json.dumps({"countries": {"LU": {"source": "metoffice_uk"}}}), encoding="utf-8")
            try:
                sc.load_handover(hf)
                raise AssertionError("falsche Quelle muss abgelehnt werden")
            except ValueError:
                pass
            approved = sc.load_handover(Path(__file__).with_name("europe_anomaly_ghcn_handover.json"))
            assert approved == frozenset({"RO", "IC"})
            assert {"anm_ro", "vedur_is"} <= {s.key for s in src.select_specs(None, approved)}
    finally:
        p.restore()
    passed("Stufe C · Kommandozeile: Prüflauf ohne Export mit Bericht, Freigabe exportiert, Freigabedatei wird geprüft")


# =========================================================================== Stufe C: Rumänien (ANM)
RO_WSI = {"A": "0-20000-0-15015", "B": "0-20000-0-15090", "C": "0-20000-0-15000"}


def anm_geojson() -> dict:
    feats = []
    for key, wsi, lat, lon, edr in (("A", RO_WSI["A"], 47.78, 23.94, True), ("B", RO_WSI["B"], 47.16, 27.63, True),
                                    ("C", RO_WSI["C"], 48.19, 26.57, False)):
        feats.append({"type": "Feature", "id": wsi, "geometry": {"type": "Point", "coordinates": [lon, lat]},
                      "properties": {"wsi": wsi, "name": f"STATION {key}", "name_display": f"Station {key}",
                                     "elevation_m": 300.0, "lat": lat, "lon": lon, "has_edr_location": edr}})
    return {"type": "FeatureCollection", "features": feats}


def anm_csv(data: dict, year: int, bad_qc: set) -> str:
    """Portal-Jahresdatei aus {wsi: {Datum: (tx, tn)}} (Zehntelgrad); Tage in bad_qc bekommen qc=1."""
    f = lambda v: "" if v is None else f"{v / 10:.1f}"
    lines = ["wsi,date,ff,p,r,ta,tn,tx,r_trace,qc"]
    for wsi in sorted(data):
        for d in sorted(x for x in data[wsi] if x.year == year):
            tx, tn = data[wsi][d]
            lines.append(f"{wsi},{d.isoformat()},1.0,1013.0,0.0,,{f(tn)},{f(tx)},false,{1 if (wsi, d) in bad_qc else 0}")
    return "\n".join(lines) + "\n"


def test_anm_romania() -> None:
    import europe_anomaly_stage_c as sc
    ro = importlib.import_module("update_anm_romania_daily")
    ro.self_test()
    series = {k: {d: v for d, v in synth(1950, 2027, seed, gap=0.004, half_missing=0.004).items()}
              for k, seed in (("A", 901), ("B", 902), ("C", 903))}
    state = {"portal_until": date(2026, 11, 28), "edr_until": date(2026, 11, 29), "downloads": []}
    bad_qc = {(RO_WSI["C"], d) for d in sorted(d for d, v in series["C"].items()                 # qc != 0 -> verworfen
                                                 if d.year == 2024 and d.month == 7 and None not in v)[:2]}
    effective = {k: {d: v for d, v in ser.items() if (RO_WSI[k], d) not in bad_qc} for k, ser in series.items()}

    def portal(year):
        state["downloads"].append(year)
        data = {RO_WSI[k]: {d: v for d, v in ser.items() if d <= state["portal_until"]} for k, ser in series.items()}
        return anm_csv(data, year, bad_qc) if any(d.year == year for v in data.values() for d in v) else None

    def edr(wsi, first, last):
        key = next(k for k, w in RO_WSI.items() if w == wsi)
        shift = dt.timedelta(days=1) if key == "B" else dt.timedelta(0)                  # B: falsche Tageszuordnung
        days = [(d + shift, None if tx is None else tx / 10, None if tn is None else tn / 10)
                for d, (tx, tn) in sorted(series[key].items()) if d <= state["edr_until"]]
        return [x for x in days if first <= x[0] <= last], Counter()

    sids = {k: f"ANM:{RO_WSI[k][-5:]}" for k in RO_WSI}
    gm = {"RO000015015": core.StationMeta("RO000015015", 47.75, 23.98, 503.0, "OCNA SUGATAG", "RO", "Romania", "GHCN", "x"),
          "RO000015090": core.StationMeta("RO000015090", 47.17, 27.63, 74.0, "IASI", "RO", "Romania", "GHCN", "x")}
    shifted_b = {d + dt.timedelta(days=1): v for d, v in series["B"].items()}                 # GHCN mit Datumsversatz
    gcur = {"RO000015015": current_from_series(series["A"], 2026, date(2026, 11, 25)),
            "RO000015090": current_from_series(shifted_b, 2026, date(2026, 11, 25))}
    p = Patched()
    p.set(ro, "fetch_stations", lambda: ro.parse_stations(anm_geojson()))
    p.set(ro, "download_year", portal)
    p.set(ro, "fetch_edr", edr)
    p.set(ro, "utc_today", lambda: date(2026, 11, 30))
    p.set(sc, "fetch_ghcn_current", lambda ctx, codes: (gm, gcur))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            spec = src.SPEC_BY_KEY["anm_ro"]
            ctx = src.Ctx(year=2026, cache_dir=Path(tmp), log=lambda m: None, workers=3)
            results = src.run_sources(ctx, [spec])
            assert "anm_ro" not in {r.key for r in results} and len(ctx.shadow) == 1     # Prüfmodus
            res = ctx.shadow[0]
            assert res.status == "ok", res.message
            assert set(res.stations) == set(sids.values()) and res.stations[sids["A"]].country_code == "RO"
            for k in RO_WSI:
                check_engine_against_series(res.engines[sids[k]], upto(effective[k], 2025), step=23)
            for ri in range(len(E.REFERENCES)):
                check_engine_against_series(res.engines[sids["C"]], upto(effective["C"], 2025), ri, step=73)
            # A: EDR (einen Tag aktueller), B: Anschlusstest wegen Versatz nicht bestanden -> Portal, C: ohne EDR -> Portal
            assert res.current[sids["A"]] == current_from_series(series["A"], 2026, date(2026, 11, 29))
            assert res.current[sids["B"]] == current_from_series(series["B"], 2026, date(2026, 11, 28))
            assert res.current[sids["C"]] == current_from_series(series["C"], 2026, date(2026, 11, 28))
            join = json.loads(sc.ro_join_path(ctx, 2026).read_text(encoding="utf-8"))
            assert join["edr_used"] == 1 and join["portal_used"] == 2 and join["failed"] == [sids["B"]]
            assert join["stations"][sids["A"]]["accepted"] and join["stations"][sids["A"]]["tmax"]["n"] >= 300
            assert any("Versatz" in r for r in join["stations"][sids["B"]]["reasons"])
            assert join["portal_latest"] == "2026-11-28" and join["edr_latest"] == "2026-11-29" and join["portal_qc"]["rejected_qc_not_0"] == 2, {k: join[k] for k in ("portal_latest", "edr_latest", "portal_qc")}
            assert any(n.startswith("Laufendes Jahr: 1 Stationen aus der ANM-EDR-API (Datenstand 2026-11-29") for n in res.notes)
            rep = ctx.stage_c_report["sources"][0]
            pairs = {q["station"]: q for q in rep["ghcn_comparison"]["pairs"]}
            assert pairs[sids["A"]]["match"] == "WMO" and pairs[sids["A"]]["tmax"]["share_within_0_1"] == 1.0
            assert pairs[sids["A"]]["tmax"]["best_lag"] == 0 and pairs[sids["B"]]["tmin"]["best_lag"] == 1
            assert rep["ghcn_comparison"]["pairs_ok"] == 1 and not rep["ready_for_handover"]
            assert any("Station B" in q and "Versatz" in q for q in rep["open_points"])
            assert sc.national_wmo(sids["A"]) == "15015" and sc.national_wmo("ANM:1501") is None
            hf = Path(tmp) / "h.json"
            hf.write_text(json.dumps({"countries": {"RO": {"source": "anm_ro"}}}), encoding="utf-8")
            assert sc.load_handover(hf) == frozenset({"RO"})
            assert "RO" in src.ghcn_rest_note(()) and "PT" in src.ghcn_rest_note(())
            # Jahreswechsel: nur das abgeschlossene Jahr wird geladen, keine vollständige Neuberechnung
            state["downloads"].clear()
            p.set(ro, "utc_today", lambda: date(2027, 1, 5))
            y27 = src.Ctx(year=2027, cache_dir=Path(tmp), log=lambda m: None, workers=3)
            p.set(src, "_today", lambda: date(2027, 1, 5))     # allgemeiner Jahresabschluss: Engine-Stand + Jahresvorrat
            src.run_sources(y27, [spec])
            prov = src.read_engine_cache(y27, "anm_ro", 2026)
            assert prov is not None and prov["closing"]["provisional"], prov and prov.get("closing")
            assert prov["closing"]["latest"] == "2026-11-29" and y27.shadow[0].status == "failed"       # 2027 noch ohne Werte
            assert "weder über die EDR-API noch über das Portal" in y27.shadow[0].message
            assert set(state["downloads"]) <= {2025, 2026, 2027}, state["downloads"]    # nur Anschluss- und Abschlussjahre
            state.update(portal_until=date(2027, 1, 3), edr_until=date(2027, 1, 4))
            state["downloads"].clear()
            y27b = src.Ctx(year=2027, cache_dir=Path(tmp), log=lambda m: None, workers=3)
            src.run_sources(y27b, [spec])
            r27 = y27b.shadow[0]
            assert r27.status == "ok", r27.message
            assert set(state["downloads"]) <= {2025, 2026, 2027}, state["downloads"]    # nur Anschluss- und Abschlussjahre
            closing = src.read_engine_cache(y27b, "anm_ro", 2026)["closing"]
            assert not closing["provisional"] and closing["coverage"]["complete"], closing
            for k in RO_WSI:
                finals_equal(r27.engines[sids[k]], src_finalize(upto(effective[k], 2026)))
            assert r27.current[sids["A"]] == current_from_series(series["A"], 2027, date(2027, 1, 4))
    finally:
        p.restore()
        src.uninstall_hooks()
    passed("Stufe C · Rumänien: Portal-Historie (qc=0), EDR nur nach Anschlusstest, GHCN-Vergleich mit Versatzprüfung, "
           "Prüfmodus, 5 Referenzen, Jahreswechsel ohne Neuberechnung")


# =========================================================================== Ablauf
def setup_paths() -> None:
    here = Path(__file__).resolve().parent
    for cand in (here, here / "adapters"):
        if cand.is_dir() and str(cand) not in sys.path:
            sys.path.insert(0, str(cand))


def test_engine_selftest() -> None:
    E.self_test()
    passed("Engine-Selbsttest: Normale, 80-%-Regel, Rekorde, Zusammenführen, Schaltjahre")


TESTS = [
    test_engine_selftest,
    test_core_dwd, test_core_ghcn, test_core_meteofrance, test_austria, test_poland,
    test_aemet, test_knmi, test_belgium, test_meteoswiss, test_dmi, test_smhi, test_frost, test_fmi, test_compact_runner,
    test_hungary, test_ireland, test_estonia, test_slovenia, test_slovenia_runner,
    test_chmi_packed,
    test_export, test_last_value_date, test_validate_last_date, test_export_leap_day, test_runner, test_run_knmi_integration, test_cli,
    test_stage_c_history, test_meteolux, test_uk_overlap, test_metoffice_uk, test_stage_c_cli,
    test_append_year_exact, test_year_close_all_sources,
    test_adapter_history_inventory, test_adapter_history_fallback, test_dmi_current_after_year_close,
    test_year_change_simulation,
]

def test_anm_ghcn_provenance() -> None:
    import europe_anomaly_stage_c as sc
    def meta(sid, name, lon, wmo=None):
        return core.StationMeta(sid, 44.17, lon, 10.0, name, "RO", "Romania", "x", "x", wmo)
    a, b, gid = "ANM:15480", "ANM:15483", "ROE00108892"
    stations = {a: meta(a, "Constanța", 28.63), b: meta(b, "Constanța Dig", 28.631)}
    g = {gid: meta(gid, "CONSTANTA", 28.632, "15480")}
    vals = {"01-01": (100, 20260101), "01-02": (120, 20260102)}
    n = src.SourceResult("anm_ro", "ANM", "C", ("RO",), stations=stations,
                         current={a: {"TMAX": vals}, b: {"TMAX": vals}})
    cur = sc.ComparisonCurrent({gid: {"TMAX": {"01-01": (100, 20260101), "01-02": (90, 20260102)}}})
    cur.flags = {(gid, "TMAX", "01-01"): ("", "E"), (gid, "TMAX", "01-02"): ("H", "2")}
    r = sc.compare_with_ghcn(n, g, cur)
    assert len(r["pairs"]) == 1 and r["pairs"][0]["station"] == a
    assert r["pairs"][0]["match"] == "WMO" and b in r["unmatched_national"]
    tx = r["pairs"][0]["tmax"]
    assert tx["n"] == 1 and tx["share_within_0_1"] == 1.0 and tx["hourly_n"] == 1 and tx["hourly_mean_diff_c"] == 3.0
    passed("ANM: eindeutige WMO-Zuordnung, keine doppelte Küstenstation, Stundenextreme getrennt")


def test_vedur_iceland() -> None:
    import update_vedur_iceland_daily as ice
    import europe_anomaly_stage_c as sc
    ice.self_test()
    today = date(2026, 11, 30)
    fixture = [{"station":1,"type":"sk","name":"Reykjavík","lat":64.1,"lon":-21.9,
                "start":2024,"wigos":"0-20000-0-04030"},
               {"station":2,"type":"sj","name":"Reykjavík","lat":64.1,"lon":-21.9001,"start":2024}]
    calls = Counter()
    fail = {"active": True}
    def fake(kind, sid, first, last):
        calls[sid,first.year] += 1
        if sid == 2 and first.year == 2025 and fail["active"]:
            raise RuntimeError("simulated 429")
        rows = []
        d = first
        while d <= last:
            x = ((d.toordinal() * 37) % 161) / 10
            a,b = ("tx","tn") if kind=="aws" else ("txx","tnn")
            rows.append({"time":d.isoformat(),a:x,b:x-5})
            d += dt.timedelta(days=1)
        return rows
    p=Patched()
    p.set(ice,"fetch_stations",lambda:fixture)
    p.set(ice,"fetch_days",fake)
    p.set(ice,"utc_today",lambda:today)
    p.set(sc,"fetch_ghcn_current",lambda ctx,codes: ({},{}))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            spec=src.SPEC_BY_KEY["vedur_is"]
            ctx=src.Ctx(year=2026,cache_dir=Path(tmp),workers=2,log=lambda m:None)
            assert spec not in src.select_specs(None,ctx.ghcn_handover)
            src.run_sources(ctx,[spec])
            assert ctx.shadow[0].status=="building"
            fail["active"]=False
            results=src.run_sources(ctx,[spec])
            assert all(r.key!="vedur_is" for r in results)
            res=ctx.shadow[0]
            assert res.status=="ok",res.message
            assert calls[1,2024]==calls[2,2024]==calls[1,2025]==1 and calls[2,2025]==2
            assert set(res.engines)==set(res.current)=={"VEDUR:sk:1","VEDUR:sj:2"}
            assert "11-30" not in res.current["VEDUR:sk:1"]["TMAX"]
            detail=json.loads((Path(tmp)/"stage_c"/"vedur_is_pruefung_2026.json").read_text())
            assert detail["same_site_pairs"][0]["accepted"] and not detail["synop_day_window_verified"]
            assert not ctx.stage_c_report["sources"][0]["ready_for_handover"]
            assert any("Messfenster" in q for q in ctx.stage_c_report["sources"][0]["open_points"])
    finally:
        p.restore()
        src.uninstall_hooks()
    passed("Island: Tages-QC, fortsetzbare Stationsjahre, getrennte SYNOP/AWS, Überlappung und Freigabesperre")


TESTS.extend([test_anm_romania, test_anm_ghcn_provenance, test_vedur_iceland])


def test_chmi_month_rollover_cache() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        ctx = src.Ctx(year=2026, cache_dir=Path(tmp), log=lambda m:None)
        prev = {"CHMI:X":{"TMAX":{"10-31":(110,20261031),"11-28":(90,20261128)},"TMIN":{"11-28":(10,20261128)}},
                "CHMI:Y":{"TMAX":{"11-28":(100,20261128)}}}
        src.update_year_store(ctx,"chmi_cz",2026,prev)
        current = {"CHMI:X":{"TMAX":{"10-31":(120,20261031)}}}
        n, latest = src.restore_chmi_missing_months(ctx,current,{"CHMI:X":object()})
        assert (n,latest)==(2,20261128)
        assert current["CHMI:X"]["TMAX"]["10-31"]==(120,20261031)
        assert current["CHMI:X"]["TMAX"]["11-28"]==(90,20261128)
        assert "CHMI:Y" not in current
        current = {"CHMI:X":{"TMAX":{"11-29":(130,20261129)}}}
        n, latest = src.restore_chmi_missing_months(ctx,current,{"CHMI:X":object()})
        assert "11-28" not in current["CHMI:X"]["TMAX"]
    passed("CHMI: fehlender Monat aus gleicher Quelle erhalten, Korrekturen und Metadaten geschützt")


TESTS.append(test_chmi_month_rollover_cache)


def test_hold_last_valid_on_fetch_failure() -> None:
    """Ausfall eines Landes (wie ARSO HTTP 503): Die Karte wird für alle anderen veröffentlicht, das ausgefallene Land
    erscheint mit seinem letzten gültigen Stand (gekennzeichnet), nie mit Werten einer anderen Quelle."""
    import shutil
    year = 2026
    fixture, _fx = build_export_fixture(year)
    good = fixture[0]                                               # echte Engines, Klimamittel und Rekorde
    s_hist = synth(1981, 2025, 301, gap=0.01)
    s_cur = synth(year, year, 302, gap=0.0, half_missing=0.0)
    si1, si2 = "SI:1", "SI:2"
    si_meta = {si1: fake_meta(si1, "SI", 46.05, 14.5), si2: fake_meta(si2, "SI", 46.2, 14.8)}
    si_current = {si1: current_from_series(s_cur, year, date(year, 11, 20)),
                  si2: current_from_series(s_cur, year, date(year, 11, 18))}
    calls = {"si": 0}

    def run_good(ctx, res):
        res.stations, res.engines, res.current = dict(good.stations), dict(good.engines), dict(good.current)
        return src._finish(res, ctx, res.engines, res.stations, res.current, ["Hinweis A"])

    def run_si(ctx, res):
        calls["si"] += 1
        if mode["si_down"]:
            raise RuntimeError("HTTPError: HTTP Error 503: Service Unavailable")
        return src._finish(res, ctx, {si1: src_finalize(s_hist)}, dict(si_meta),
                           {k: {el: dict(v) for el, v in c.items()} for k, c in si_current.items()},
                           ["73 von 74 Stationen (Testhinweis)."])

    def run_cold(ctx, res):
        raise RuntimeError("HTTP Error 500")                       # Engine-Cache vorhanden, aber nie ein erfolgreicher Abruf

    mode = {"si_down": False}
    fake = (src.Spec("test_a", "Test A", "A", ("AT", "DE"), run_good), src.Spec("test_si", "Test SI", "B2.3", ("SI",), run_si),
            src.Spec("test_cold", "Test Cold", "B2.3", ("HR",), run_cold))
    real = src.SPECS
    src.SPECS = fake
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ctx = src.Ctx(year=year, cache_dir=Path(tmp) / "cache", log=lambda m: None)
            # Engine-Caches bis zum Vorjahr; test_si wie DWD/GHCN ohne Metadaten im Engine-Cache
            src.save_engine_cache(ctx, "test_a", dict(good.engines), dict(good.stations), [])
            src.save_engine_cache(ctx, "test_si", {si1: src_finalize(s_hist)}, {}, [])
            src.save_engine_cache(ctx, "test_cold", {"HR:1": src_finalize(s_hist)}, {"HR:1": fake_meta("HR:1", "HR")}, [])

            first = {r.key: r for r in src.run_sources(ctx, list(fake))}
            assert [first[k].status for k in ("test_a", "test_si", "test_cold")] == ["ok", "ok", "failed"]
            assert first["test_si"].stale is None and first["test_cold"].stale is None and not first["test_cold"].current
            store = src.load_year_store(ctx, "test_si", year)
            assert store["fetches"] == 1 and set(store["meta"]) == {si1, si2} and store["notes"] == ["73 von 74 Stationen (Testhinweis)."]

            mode["si_down"] = True
            second = {r.key: r for r in src.run_sources(ctx, list(fake))}
            held = second["test_si"]
            assert held.status == "ok" and held.stale and "503" in held.stale["reason"], held.message
            assert held.stale["latest_date"] == f"{year}-11-20" and held.stale["last_success_at"] == store["updated_at"]
            assert held.current == first["test_si"].current, "Ersatzstand weicht vom letzten gültigen Abruf ab"
            assert set(held.stations) == {si1, si2} and set(held.engines) == {si1}
            assert held.notes[0].startswith(src.STALE_NOTE_PREFIX) and "73 von 74 Stationen (Testhinweis)." in held.notes
            assert "Aktueller Abruf fehlgeschlagen" in held.message and "503" in held.message
            assert src.load_year_store(ctx, "test_si", year)["fetches"] == 1, "Ersatzstand darf den Jahresvorrat nicht fortschreiben"
            assert second["test_cold"].status == "failed" and not second["test_cold"].stations, "ohne Jahresvorrat kein Ersatz"
            assert second["test_a"].stale is None

            # Kein Ersatz im Baseline-Lauf (dort zählt nur ein echter Abruf)
            base = {r.key: r for r in src.run_sources(replace_ctx(ctx, baseline_only=True), [fake[1]])}
            assert base["test_si"].status == "failed" and base["test_si"].stale is None

            # Export: übrige Länder normal, ausgefallenes Land mit identischen Tageswerten, ausdrücklich gekennzeichnet
            out1, out2 = Path(tmp) / "run1", Path(tmp) / "run2"
            idx1 = emap.write_map(out1, list(first.values()), year, generated_at="2026-12-08T19:00:00+00:00", log=lambda m: None)
            idx2 = emap.write_map(out2, list(second.values()), year, generated_at="2026-12-13T15:00:00+00:00", log=lambda m: None)
            emap.validate_output(out1)
            emap.validate_output(out2)
            assert idx1["stale"] == [] and idx1["complete"] is False                       # test_cold fehlt in beiden Läufen
            assert [s["source"] for s in idx2["stale"]] == ["test_si"] and idx2["complete"] is False
            row2 = next(s for s in idx2["sources"] if s["key"] == "test_si")
            row1 = next(s for s in idx1["sources"] if s["key"] == "test_si")
            assert row2["stale"]["reason"].endswith("Service Unavailable") and "stale" not in row1
            assert (row2["status"], row2["stations"], row2["latest_date"]) == (row1["status"], row1["stations"], row1["latest_date"])
            assert idx2["stations_id"] == idx1["stations_id"] and idx2["station_count"] == idx1["station_count"]
            for day in sorted((out1 / "calendar").glob("*.json.gz")):
                assert read_gz_json(day) == read_gz_json(out2 / "calendar" / day.name), day.name
            # Prüfung des Workflows: keine bisherige Quelle fehlt oder fällt zurück
            old_ok = {s["key"]: s for s in idx1["sources"] if s["status"] == "ok" and s["stations"] > 0}
            new_ok = {s["key"]: s for s in idx2["sources"] if s["status"] == "ok" and s["stations"] > 0}
            assert all(k in new_ok and new_ok[k]["latest_date"] >= v["latest_date"] for k, v in old_ok.items())
            # Ein Index, der einen Ersatzstand als vollständig ausgibt, wird abgelehnt
            broken = json.loads((out2 / "index.json").read_text(encoding="utf-8"))
            broken["complete"] = True
            (out2 / "index.json").write_text(json.dumps(broken), encoding="utf-8")
            try:
                emap.validate_output(out2)
                raise AssertionError("complete = true trotz Ersatzstand akzeptiert")
            except RuntimeError:
                pass
            shutil.rmtree(out2)
    finally:
        src.SPECS = real
    passed("Quellenausfall: letzter gültiger Stand derselben Quelle, gekennzeichnet; übrige Länder werden veröffentlicht")


def replace_ctx(ctx, **changes):
    from dataclasses import replace
    return replace(ctx, **changes)


TESTS.append(test_hold_last_valid_on_fetch_failure)


def run_all(only: str = "") -> None:
    setup_paths()
    stubbed = stub_missing_modules()
    if stubbed:
        print(f"(Test-Platzhalter für {len(stubbed)} nicht vorhandene Länder-Module; sie werden von diesen Tests nicht benutzt)")
    for fn in TESTS:
        if only and only not in fn.__name__:
            continue
        fn()
    print(f"\n{len(PASSED)} Tests bestanden, {len(SKIPPED)} übersprungen.")
    if SKIPPED:
        for name, why in SKIPPED:
            print(f"  übersprungen: {name} ({why})")


if __name__ == "__main__":
    run_all(sys.argv[1] if len(sys.argv) > 1 else "")
