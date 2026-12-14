"""Tests für scripts/diagnose_synop_attribution.py (nur lesende Diagnose der SYNOP-Tageszuordnung)."""
import gzip
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "vendor" / "synop-anomalies" / "src"))
import diagnose_synop_attribution as d  # noqa: E402
from synop_anomalies.daily import compute_daily  # noqa: E402
from synop_anomalies.store import SCHEMA  # noqa: E402


def test_continent_from_wmo_block():
    assert [d.continent(w) for w in ("10384", "27612", "23849", "48455", "60150", "72208", "83780", "89606", "94610",
                                     "04030", "04250")] == [
        "Europa", "Europa", "Asien", "Asien", "Afrika", "Nord- und Mittelamerika", "Südamerika", "Antarktis",
        "Ozeanien, Südwestpazifik", "Europa", "Nord- und Mittelamerika"]


def _cls(value, kind, ext, cnt):
    return int(d.classify_period([value], kind, {h: [v] for h, v in ext.items()}, {h: [v] for h, v in cnt.items()})[0])


def test_classify_period_only_claims_shorter_window_when_longer_was_checked():
    ext = {6: 10.0, 12: 12.0, 24: 15.0}
    cnt = {6: 2, 12: 4, 24: 8}
    assert _cls(15.2, "tmax", ext, cnt) == 24
    assert _cls(12.1, "tmax", ext, cnt) == 12                            # 24 h geprüft und widerlegt
    assert _cls(12.1, "tmax", ext, {6: 2, 12: 4, 24: 2}) == -1          # 24 h nicht prüfbar
    assert _cls(10.0, "tmax", ext, cnt) == 6
    assert _cls(9.0, "tmax", ext, cnt) == 0
    assert _cls(9.0, "tmax", ext, {6: 1, 12: 1, 24: 1}) == -1
    assert _cls(-3.0, "tmin", {6: 0.0, 12: -1.0, 24: -3.1}, cnt) == 24
    assert _cls(5.0, "tmax", {6: float("nan"), 12: float("nan"), 24: float("nan")}, {6: 0, 12: 0, 24: 0}) == -1


def test_parse_access_lines_real_format():
    header = ('"STATION","DATE","LATITUDE","LONGITUDE","ELEVATION","NAME","PRCP","PRCP_ATTRIBUTES","SNWD","SNWD_ATTRIBUTES",'
              '"TMAX","TMAX_ATTRIBUTES","TMIN","TMIN_ATTRIBUTES","TAVG","TAVG_ATTRIBUTES"')
    lines = [
        '"USW00013782","2026-12-04","32.775","-79.9239","3.0","DOWNTOWN CHARLESTON, SC US",,,,,"  156",",,W,2400","   44",",,W,2400",,',
        '"USW00013782","2026-12-05","32.775","-79.9239","3.0","DOWNTOWN CHARLESTON, SC US",,,,,"  170",",,S",,,,',
        '"USW00013782","2026-12-06","32.775","-79.9239","3.0","DOWNTOWN CHARLESTON, SC US",,,,,"  171",",I,W,2400","   50",",,W,2400",,',
        '"USW00013782","2026-12-07","32.775","-79.9239","3.0","DOWNTOWN CHARLESTON, SC US",,,,,"  180",",,2","   60",",,1",,',
        '"USW00013782","2026-11-01","32.775","-79.9239","3.0","DOWNTOWN CHARLESTON, SC US",,,,,"  200",",,W,2400",,,,']
    out, earliest = d.parse_access_lines(header, lines, date(2026, 12, 1))
    assert out == {"tmax": {"2026-12-04": (15.6, "W"), "2026-12-07": (18.0, "2")},   # GSOD und QC-Kennzeichen fehlen,
                   "tmin": {"2026-12-04": (4.4, "W"), "2026-12-06": (5.0, "W"), "2026-12-07": (6.0, "1")}}  # SSOD markiert
    assert earliest == "2026-11-01"


def test_ghcn_tail_grows_until_window_is_covered(monkeypatch):
    header = '"STATION","DATE","TMAX","TMAX_ATTRIBUTES"\n'
    body = "".join(f'"X","{(date(2026, 1, 1) + timedelta(days=i)).isoformat()}","{100 + i}",",,E"\n' for i in range(300))
    whole = (header + body).encode()
    calls = []

    def fake_get(url, rng, size):
        calls.append(rng)
        return whole[:16384] if rng.startswith("bytes=0-") else whole[-size:]

    monkeypatch.setattr(d.Ghcn, "_get", staticmethod(fake_get))
    monkeypatch.setattr(d, "TAIL_STEPS", (2000, 8000, 64000))
    out = d.Ghcn(1).station("X", date(2026, 6, 1))
    assert out["tmax"]["2026-06-01"] == ((100 + 151) / 10, "E") and len(calls) == 3   # Kopf, 2000 zu kurz, 8000 reicht


def _truth(base, lon_offset_h, hours, smooth=False):
    """Stündlicher Verlauf: Maximum 15 Uhr, Minimum 3 Uhr Ortszeit; Tagesniveau je Ortstag (stetig: zwischen den
    Mittagen linear verbunden, ohne Sprung um Mitternacht)."""
    out = {}
    for t in hours:
        local = t + timedelta(hours=lon_offset_h)
        h = local.hour + local.minute / 60
        level = base[local.date()]
        if smooth:
            other = local.date() + timedelta(days=1 if h >= 12 else -1)
            w = abs(h - 12) / 24
            level = (1 - w) * level + w * base.get(other, level)
        out[t] = level + 8 * np.sin(2 * np.pi * (h - 9) / 24)
    return out


def _station_reports(wmo, lon, days, tmax_rules, tmin_rules, seed, smooth=False):
    """SYNOP-Meldungen alle 3 h; Extremwertgruppen nach Regeln {UTC-Stunde: Zeitraum in Stunden}."""
    rng = np.random.default_rng(seed)
    off = d.utc_offset_h(lon)
    first = days[0] - timedelta(days=2)
    local_days = [first + timedelta(days=i) for i in range(-1, len(days) + 5)]
    base = dict(zip(local_days, np.cumsum(rng.normal(0, 3.5, len(local_days))) + 10))
    t0 = datetime.combine(first, datetime.min.time(), timezone.utc)
    hours = [t0 + timedelta(hours=i) for i in range((len(days) + 4) * 24)]
    temp = _truth(base, off, hours, smooth)
    rows = []
    for t in hours:
        if t.hour % 3:
            continue
        rec = {"station": wmo, "obs_time": t, "temp": round(temp[t], 1), "tmax": None, "tmin": None}
        if t.hour in tmax_rules:
            rec["tmax"] = round(max(temp[x] for x in hours if t - timedelta(hours=tmax_rules[t.hour]) < x <= t), 1)
        if t.hour in tmin_rules:
            rec["tmin"] = round(min(temp[x] for x in hours if t - timedelta(hours=tmin_rules[t.hour]) < x <= t), 1)
        rows.append(rec)
    truth = {"tmax": {}, "tmin": {}}
    for day in local_days:
        vals = [temp[x] for x in hours if (x + timedelta(hours=off)).date() == day]
        if len(vals) == 24:
            truth["tmax"][day.isoformat()] = round(max(vals), 1)
            truth["tmin"][day.isoformat()] = round(min(vals), 1)
    return rows, truth


class FakeGhcn:
    def __init__(self, values, sources=None):
        sources = sources or {}
        self.values = {g: {el: {day: (v, sources.get(g, "E")) for day, v in days.items()} for el, days in els.items()}
                       for g, els in values.items()}

    def fetch(self, gids, first):
        return {g: v for g, v in self.values.items() if g in set(gids)}


def _db(path, rows):
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO reports (station, obs_time, temp, tmax, tmin, ingested_at) VALUES (?, ?, ?, ?, ?, ?)",
                    [(r["station"], r["obs_time"].strftime(d.TIME_FMT), r["temp"], r["tmax"], r["tmin"], "x") for r in rows])
    con.commit()
    con.close()


def test_simulation_equals_production_when_attribution_is_unchanged():
    days = [date(2026, 10, 1) + timedelta(days=i) for i in range(10)]
    rows, _ = _station_reports("72001", -90.0, days, {0: 12, 12: 24}, {12: 12, 0: 24}, 3)
    reports = pd.DataFrame(rows)
    reports["obs_time"] = pd.to_datetime(reports["obs_time"], utc=True)
    reports[["temp", "tmax", "tmin"]] = reports[["temp", "tmax", "tmin"]].astype(float)
    prod = compute_daily(reports, {"72001": -90.0}, **d.PROD).set_index("date")
    local = reports["obs_time"] + pd.Timedelta(hours=d.utc_offset_h(-90.0))
    same = d.simulate(reports, {"72001": -90.0}, local.dt.date, local.dt.date).set_index("date")
    common = prod.index.intersection(same.index)
    assert len(common) >= 10
    for col in ("tmax", "tmin", "tmax_source", "tmin_source"):
        assert list(prod.loc[common, col]) == list(same.loc[common, col]), col


def test_end_to_end_detects_previous_day_attribution_and_keeps_europe(tmp_path):
    days = [date(2026, 6, 1) + timedelta(days=i) for i in range(140)]
    us, us_truth = _station_reports("72001", -90.0, days, {0: 12, 12: 24}, {12: 12, 0: 24}, 7)     # Morgenmeldung: 24-h-Max
    eu, eu_truth = _station_reports("10001", 10.0, days, {18: 12}, {6: 12}, 11)                   # Europa: 12-h-Extreme
    asia, asia_truth = _station_reports("48001", 100.0, days, {12: 12, 0: 24}, {0: 12}, 13)        # nur SSOD
    db = tmp_path / "synop.sqlite"
    _db(db, us + eu + asia)
    before = (db.stat().st_mtime_ns, db.stat().st_size)
    archive = tmp_path / "archiv"
    written = d.snapshot(db, archive)
    assert (db.stat().st_mtime_ns, db.stat().st_size) == before                                     # nur lesend
    assert len(written) >= 140 and (archive / "reports" / "2026-06-10.csv.gz").is_file()
    again = d.snapshot(db, archive)                                                                   # Wiederholung stabil
    assert {k: n for k, (n, _) in again.items()} == {k: n for k, (n, _) in written.items()}
    assert not any(ch for _, ch in again.values())
    index = {"records": [{"wmo": "72001", "ghcnd_id": "USW00000001", "lon": -90.0},
                         {"wmo": "10001", "ghcnd_id": "GME00000001", "lon": 10.0},
                         {"wmo": "48001", "ghcnd_id": "TH000048001", "lon": 100.0}]}
    index["records"] += [{"wmo": "72001", "ghcnd_id": "USW00000001", "lon": -90.0, "date": "2026-10-01", "element": "tmax", "value": None}]
    res = d.evaluate(archive, index, days[-1] + timedelta(days=3),
                     FakeGhcn({"USW00000001": us_truth, "GME00000001": eu_truth, "TH000048001": asia_truth},
                              {"TH000048001": "2"}), log=lambda m: None)
    na = res["produktion_kontinent"]["tmax | Nord- und Mittelamerika"]
    assert na["n"] >= 100 and na["within"] < 0.9 and na["vortag"] > 0.2 and na["mean"] > 0.2 and na["status"] == "nicht erfüllt", na
    eu_s = res["produktion_kontinent"]["tmax | Europa"]
    assert eu_s["within"] >= 0.95 and eu_s["status"] == "erfüllt", eu_s
    assert res["produktion_kontinent"]["tmin | Nord- und Mittelamerika"]["within"] >= 0.95
    # Einzelmeldungen: Morgenmeldung (12 UTC) trifft den Vortag, Abendmeldung (00 UTC) den Tag
    m12 = res["meldungen_utc"]["tmax | Nord- und Mittelamerika | 12 UTC"]
    m00 = res["meldungen_utc"]["tmax | Nord- und Mittelamerika | 00 UTC"]
    assert m12["vortag"] > 0.6 and m00["within"] > 0.9, (m12, m00)
    assert any(k.startswith("tmax | Nord- und Mittelamerika | vereinbar mit 24 h") for k in res["meldungen_zeitraum"])
    # Alle Simulationen beheben den Fehler, ohne Europa oder die Tiefstwerte zu verschlechtern
    for m in ("sim_morgen", "sim_typisch", "sim_zeitraum"):
        sim = res["simulationen"][m]["tmax | Nord- und Mittelamerika"]
        assert sim["within"] >= 0.95 and abs(sim["mean"]) <= 0.2, (m, sim)
        assert res["simulationen"][m]["tmax | Europa"]["within"] >= 0.95, m
        assert res["verschlechterung"][m] == [], (m, res["verschlechterung"][m])
    assert res["ghcn_abdeckung"]["Europa"]["mit_nationalen_werten"] == 1
    # Ohne Referenz: die Vortagssignatur erscheint nur bei den Morgenmeldungen Nordamerikas und verschwindet mit der Regel
    intern = res["intern_kontinent"]
    assert intern["tmax | Nord- und Mittelamerika | produktion"]["vortag"] > 0.25, intern
    assert intern["tmax | Europa | produktion"]["vortag"] < 0.03, intern
    assert intern["tmax | Nord- und Mittelamerika | sim_morgen"]["vortag"] < 0.03, intern
    assert list(intern)[4:8] == ["tmax | Europa | produktion", "tmax | Europa | sim_typisch", "tmax | Europa | sim_morgen",
                                 "tmax | Europa | sim_zeitraum"]
    assert (archive / "intern" / "2026-07-01.csv.gz").is_file()
    asia_rows = intern["tmax | Asien | produktion"]                    # nur die jüngsten Tage, ohne GHCN-Paare
    assert 1 <= asia_rows["n"] <= d.RECENT_DAYS, asia_rows
    assert "48001" not in set(d.read_archive(archive / "pairs")["wmo"])
    assert res["ghcn_abdeckung"]["Asien"] == {"stationen": 1, "mit_nationalen_werten": 0, "mit_ssod": 1, "quellen": {"2": 1},
                                              "median_letzter_tag": None}
    # SSOD nur getrennt: nie in der Abnahme, eigener Abschnitt; Morgenmeldung 00 UTC (06:40 Ortszeit) mit 24-h-Maximum
    assert "tmax | Asien" not in res["produktion_kontinent"]
    ssod = res["ssod"]["kontinent"]
    assert ssod["tmax | Asien | produktion"]["vortag"] > 0.25 and ssod["tmax | Asien | sim_zeitraum"]["within"] > 0.9, ssod
    assert ssod["tmax | Asien | produktion"]["n"] <= d.RECENT_DAYS
    # Archiv: Ergebnisse je Ortstag, Zusammenfassung lesbar
    assert (archive / "pairs" / "2026-07-01.csv.gz").is_file() and (archive / "meldungen" / "2026-07-01.csv.gz").is_file()
    md = d.markdown(res)
    assert "### Überblick" in md and "| tmax | Nord- und Mittelamerika | Produktion | 142 |" in md and "nicht erfüllt" in md
    assert "### Ohne Referenz" in md and "| tmax | Nord- und Mittelamerika | Produktion |" in md
    assert "### Plausibilität mit SSOD" in md and "| tmax | Asien | Produktion |" in md
    assert "| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde |" in md
    # Zweiter Lauf: Ergebnisse älterer Tage bleiben eingefroren und zählen weiter mit
    res2 = d.evaluate(archive, index, days[-1] + timedelta(days=3), FakeGhcn({}), log=lambda m: None)
    assert res2["produktion_kontinent"]["tmax | Nord- und Mittelamerika"]["n"] == na["n"]


def test_too_few_station_days_are_not_judged():
    rows = pd.DataFrame({"value": [1.0] * 100, "g_prev": [np.nan] * 100, "g_day": [1.0] * 100, "g_next": [np.nan] * 100})
    d.add_match(rows)
    assert d.stats(rows.iloc[:99])["status"] == "zu wenige Daten"
    assert d.stats(rows)["status"] == "erfüllt"
    biased = rows.assign(value=1.3)
    d.add_match(biased)
    assert d.stats(biased)["status"] == "nicht erfüllt" and d.stats(biased)["mean"] == 0.3


def test_merge_archive_keeps_rows_missing_in_later_run(tmp_path):
    base = pd.DataFrame({"date": [date(2026, 7, 1)] * 2, "wmo": ["72001", "10001"], "ghcnd_id": ["U", "G"],
                         "element": ["tmax"] * 2, "method": ["produktion"] * 2, "source": ["reported"] * 2,
                         "value": [20.0, 18.0], "g_prev": [None] * 2, "g_day": [20.0, 17.0], "g_next": [None] * 2,
                         "g_quelle": ["W", "E"]})
    assert d.merge_archive(tmp_path, base, d.PAIR_FIELDS, ["wmo", "element", "method"]) == 1
    later = base.iloc[[1]].assign(g_day=18.0)                             # GHCN nachgeliefert/korrigiert, 72001 fehlt
    assert d.merge_archive(tmp_path, later, d.PAIR_FIELDS, ["wmo", "element", "method"]) == 1
    assert d.merge_archive(tmp_path, later, d.PAIR_FIELDS, ["wmo", "element", "method"]) == 0   # unverändert: keine neuen Bytes
    rows = d.read_archive(tmp_path).set_index("wmo")
    assert rows.loc["72001", "g_day"] == 20.0 and rows.loc["10001", "g_day"] == 18.0


def test_snapshot_opens_database_read_only(tmp_path):
    db = tmp_path / "synop.sqlite"
    t = datetime(2026, 12, 1, 6, tzinfo=timezone.utc)
    _db(db, [{"station": "10384", "obs_time": t, "temp": 1.5, "tmax": None, "tmin": -2.0}])
    db.chmod(0o444)
    try:
        result = d.snapshot(db, tmp_path / "archiv")
    finally:
        db.chmod(0o644)
    assert result == {"2026-12-01": (1, True)}
    with gzip.open(tmp_path / "archiv" / "reports" / "2026-12-01.csv.gz", "rt") as fh:
        assert fh.read().splitlines() == ["station,obs_time,temp,tmax,tmin", "10384,2026-12-01T06:00Z,1.5,,-2.0"]


def test_replica_check_compares_published_values():
    prod = pd.DataFrame({"station": ["10384"], "date": [date(2026, 12, 1)], "tmax": [5.0], "tmax_source": ["reported"],
                         "tmin": [-1.0], "tmin_source": ["derived"]})
    index = {"records": [{"wmo": "10384", "date": "2026-12-01", "element": "tmax", "value": 5.0},
                         {"wmo": "10384", "date": "2026-12-01", "element": "tmin", "value": -1.4}]}
    rep = d.replica_check(prod, index, date(2026, 12, 3))
    assert rep == {"verglichen": 2, "gleich": 0.5, "tage": ["2026-12-01"]}


def test_snapshot_reproduces_production_store(tmp_path):
    """Echte TAC-Bulletins über den produktiven Parser und Speicher; der Schnappschuss gibt dieselben Werte zurück."""
    sys.path.insert(0, str(ROOT / "vendor" / "synop-anomalies" / "tests"))
    from conftest import SAMPLE_SYNOP
    from synop_anomalies.store import ReportStore
    from synop_anomalies.tac import parse_bulletins

    store = ReportStore(tmp_path / "synop.sqlite")
    parsed = parse_bulletins(SAMPLE_SYNOP, datetime(2026, 12, 3, 10, tzinfo=timezone.utc))
    assert store.upsert_reports(parsed.reports) >= 5
    expected = store.load_reports(datetime(2026, 12, 1, tzinfo=timezone.utc), datetime(2026, 12, 5, tzinfo=timezone.utc))
    store.close()
    d.snapshot(tmp_path / "synop.sqlite", tmp_path / "archiv")
    got = d.load_reports(tmp_path / "archiv", date(2026, 12, 1), date(2026, 12, 5))
    exp = expected[d.REPORT_COLS].sort_values(["station", "obs_time"]).reset_index(drop=True)
    exp = exp[exp[["temp", "tmax", "tmin"]].notna().any(axis=1)].reset_index(drop=True)
    pd.testing.assert_frame_equal(got[d.REPORT_COLS].astype({"station": object}), exp.astype({"station": object}),
                                  check_dtype=False)
    assert got.loc[got["station"] == "15420", ["tmax", "tmin"]].iloc[0].tolist() == [-4.3, -10.3]   # 11043 = −4,3 °C


def test_period_profile_learns_window_per_station_hour_without_reference():
    """24-h-Gruppe am Ende des Ortstags (wie Kanada um 06 UTC) wird erkannt und allein dem Tag zugeordnet."""
    days = [date(2026, 11, 1) + timedelta(days=i) for i in range(30)]
    rows, truth = _station_reports("71001", -90.0, days, {6: 24, 12: 24, 18: 12}, {6: 24, 18: 24}, 21, smooth=True)
    reports = pd.DataFrame(rows)
    reports["obs_time"] = pd.to_datetime(reports["obs_time"], utc=True)
    reports[["temp", "tmax", "tmin"]] = reports[["temp", "tmax", "tmin"]].astype(float)
    prof = d.period_profile(reports)
    assert prof[("tmax", "71001", 6)] == 24 and prof[("tmin", "71001", 6)] == 24
    assert prof[("tmax", "71001", 18)] in (12, 18)
    sim = d.daily_methods(reports, {"71001": -90.0}, d.report_details(reports), prof)["sim_zeitraum"].set_index("date")
    prod = d.compute_daily(reports, {"71001": -90.0}, **d.PROD).set_index("date")
    for el in ("tmax", "tmin"):
        diff = np.array([sim.loc[x, el] - truth[el][x.isoformat()] for x in days[2:-2]])
        before = np.array([prod.loc[x, el] - truth[el][x.isoformat()] for x in days[2:-2]])
        # Fenster (00, 24] statt [00, 24) wie bei echten Klimatagen: einzelne Tage an der Grenze weichen ab
        assert np.mean(np.abs(diff) <= 0.5) >= 0.9, (el, diff)
        assert np.mean(np.abs(before) <= 0.5) < np.mean(np.abs(diff) <= 0.5) - 0.1, (el, before)   # Produktion verfehlt den Tag
