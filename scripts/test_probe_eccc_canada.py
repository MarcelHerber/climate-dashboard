#!/usr/bin/env python3
"""Tests für probe_eccc_canada.py gegen einen lokalen Scheinserver.

ALLE DATEN HIER SIND ERFUNDEN (Testdaten). Sie dienen nur dazu, Abruf, Seitenwechsel, Fehlerfälle und Auswertung des
Prüfskripts zu testen, und dürfen nie als Messwerte veröffentlicht oder dargestellt werden. Der Scheinserver bildet die
Abfragen nach, die laut ECCC-Dokumentation gelten: items mit limit/offset, Eigenschaftsfilter, datetime=a/b, f=json.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import math
import os
import re
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probe_eccc_canada as P  # noqa: E402

TODAY = dt.date(2026, 12, 3)


# =========================================================================== erfundene Daten
def synthetic_world() -> dict:
    """Sieben erfundene Stationen mit je einem Zweck (siehe Kommentare)."""
    def station(cid, name, prov, first, last, hourly, lat, lon):
        return {"CLIMATE_IDENTIFIER": cid, "STN_ID": cid[-3:], "STATION_NAME": name, "PROV_STATE_TERR_CODE": prov,
                "DLY_FIRST_DATE": first, "DLY_LAST_DATE": last, "HAS_HOURLY_DATA": hourly, "STATION_TYPE": "TEST",
                "TIMEZONE": "EST", "ELEVATION": "100.0", "_lat": lat, "_lon": lon}
    stations = [
        station("1000001", "ALPHA", "ON", "1950-01-01 00:00:00", "2026-12-02 00:00:00", "N", 45.0, -75.0),     # lang, vollständig
        station("1000002", "BRAVO", "QC", "2010-01-01 00:00:00", "2026-12-01 00:00:00", "Y", 46.0, -71.0),     # zu kurz für 1991–2020
        station("1000003", "CHARLIE", "BC", "1980-01-01 00:00:00", "2026-12-01 00:00:00", "N", 49.0, -123.0),  # nicht in climate-daily
        station("1000004", "DELTA OLD", "ON", "1930-01-01 00:00:00", "2004-12-31 00:00:00", "N", 43.000, -79.0),   # früher am Ort von ECHO
        station("1000005", "ECHO", "ON", "2005-01-01 00:00:00", "2026-12-02 00:00:00", None, 43.004, -79.0),   # Flags in den Daten
        station("1000006", "FOXTROT", "AB", "1960-01-01 00:00:00", "2026-05-01 00:00:00", "N", 51.0, -114.0),  # Verzeichnis veraltet
        station("1000007", "GOLF", "NT", None, None, "N", 62.0, -114.0),                                       # keine Tagesdaten
    ]
    first_last = {"1000001": (1950, 2026), "1000002": (2010, 2026), "1000003": (1980, 2026), "1000004": (1930, 2004),
                  "1000005": (2005, 2026), "1000006": (1960, 2026)}
    monthly: dict = {}
    for cid, (y0, y1) in first_last.items():
        rows = []
        for y in range(y0, y1 + 1):
            for m in range(1, 13):
                if y == 2026 and m > 11:
                    continue
                n = calendar_days(y, m)
                rows.append({"CLIMATE_IDENTIFIER": cid, "STN_ID": cid[-3:], "LOCAL_YEAR": y, "LOCAL_MONTH": m,
                             "MAX_TEMPERATURE": 20.0, "MIN_TEMPERATURE": -5.0,
                             "DAYS_WITH_VALID_MAX_TEMP": n, "DAYS_WITH_VALID_MIN_TEMP": n})
        monthly[cid] = rows
    daily: dict = {}
    spec = {"1000001": (1975, 2005), "1000002": (2010,), "1000005": (2005,)}          # Stichprobenjahre (aus den Monaten ableitbar)
    recent_last = {"1000001": dt.date(2026, 12, 1), "1000002": dt.date(2026, 11, 30), "1000005": dt.date(2026, 12, 2)}
    for cid, years in spec.items():
        days = []
        for y in years:
            days += [d for d in daterange(dt.date(y, 1, 1), dt.date(y, 12, 31))]
        days += daterange(dt.date(2026, 10, 1), recent_last[cid])
        daily[cid] = [daily_row(cid, d) for d in days]
    def set_day(cid, d, **values):
        for r in daily[cid]:
            if r["LOCAL_DATE"].startswith(d.isoformat()):
                r.update(values)
                return
        raise KeyError((cid, d))

    for d in daterange(dt.date(2005, 7, 1), dt.date(2005, 7, 5)):                # ECHO: fünf Tage mit markiertem Tmax
        set_day("1000005", d, MAX_TEMPERATURE_FLAG="E")
    set_day("1000005", dt.date(2005, 7, 10), MIN_TEMPERATURE_FLAG="E")           # ... ein Tag mit markiertem Tmin
    set_day("1000005", dt.date(2026, 12, 2), MAX_TEMPERATURE_FLAG="E")           # ... und der jüngste Tag markiert
    set_day("1000001", dt.date(2005, 3, 3), MAX_TEMPERATURE=None)                # ALPHA: ein Tag ohne Tmax
    for r in monthly["1000001"]:                                                 # ... Januar 2005: Tmin an 30 von 31 Tagen gültig
        if (r["LOCAL_YEAR"], r["LOCAL_MONTH"]) == (2005, 1):
            r["DAYS_WITH_VALID_MIN_TEMP"] = 30
    set_day("1000002", dt.date(2010, 5, 5), MAX_TEMPERATURE=99.0)                # BRAVO: ein unplausibler Wert
    set_day("1000002", dt.date(2010, 5, 6), MIN_TEMPERATURE=40.0, MAX_TEMPERATURE=10.0)   # ... und Tmin > Tmax
    return {"stations": stations, "monthly": monthly, "daily": daily}


def calendar_days(y, m):
    return (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.date(y, m, 1)).days


def daterange(a, b):
    return [a + dt.timedelta(days=i) for i in range((b - a).days + 1)]


def daily_row(cid, d):
    x = 8 + 15 * math.sin(2 * math.pi * (d.timetuple().tm_yday - 110) / 365.25)
    return {"CLIMATE_IDENTIFIER": cid, "STN_ID": cid[-3:], "STATION_NAME": "X", "PROVINCE_CODE": "ON",
            "LOCAL_DATE": f"{d.isoformat()} 00:00:00", "LOCAL_YEAR": d.year, "LOCAL_MONTH": d.month, "LOCAL_DAY": d.day,
            "MAX_TEMPERATURE": round(x, 1), "MAX_TEMPERATURE_FLAG": None,
            "MIN_TEMPERATURE": round(x - 8, 1), "MIN_TEMPERATURE_FLAG": None}


# =========================================================================== Scheinserver
class Fake:
    def __init__(self, world, ranges=("date", "space", "year"), stations_cap=3, ignore_datetime=False,
                 ignore_filter_in=(), drop_daily_field=None, drop_station_field=None, omit_matched=False, fail_first=None):
        self.world, self.ranges, self.stations_cap = world, set(ranges), stations_cap
        self.ignore_datetime, self.ignore_filter_in = ignore_datetime, set(ignore_filter_in)
        self.drop_daily_field, self.drop_station_field, self.omit_matched = drop_daily_field, drop_station_field, omit_matched
        self.fail_first = fail_first                       # (Sammlung, CLIMATE_IDENTIFIER): erste Anfrage liefert 503
        self.failed = False
        self.requests: list = []
        self.lock = threading.Lock()

    def handler(self):
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def send(self, code, obj):
                body = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/geo+json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                u = urlparse(self.path)
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                with fake.lock:
                    fake.requests.append((u.path, q, dict(self.headers)))
                m = re.match(r"^/collections/([^/]+)/items$", u.path)
                if not m:
                    return self.send(404, {"code": "NotFound"})
                coll = m.group(1)
                cid = q.get("CLIMATE_IDENTIFIER")
                if fake.fail_first and fake.fail_first == (coll, cid) and not fake.failed:
                    fake.failed = True
                    return self.send(503, {"code": "Unavailable"})
                if coll == "climate-stations":
                    items = [dict({k: v for k, v in s.items() if not k.startswith("_")}) for s in fake.world["stations"]]
                    geo = [(s["_lon"], s["_lat"]) for s in fake.world["stations"]]
                    if fake.drop_station_field:
                        for it in items:
                            it.pop(fake.drop_station_field, None)
                    cap = fake.stations_cap
                elif coll == "climate-monthly":
                    items, geo, cap = list(fake.world["monthly"].get(cid, [])), None, 10000
                    if coll in fake.ignore_filter_in:
                        items = [r for rows in fake.world["monthly"].values() for r in rows][-50:]   # Zeilen einer anderen Station
                elif coll == "climate-daily":
                    items, geo, cap = [dict(r) for r in fake.world["daily"].get(cid, [])], None, 10000
                    if "datetime" in q and not fake.ignore_datetime:       # ignore_datetime: Parameter wird stillschweigend ignoriert
                        rng = q["datetime"]
                        if re.fullmatch(r"\d{4}-\d{2}-\d{2}/\d{4}-\d{2}-\d{2}", rng):
                            variant = "date"
                        elif re.fullmatch(r"\d{4}-\d{2}-\d{2} 00:00:00/\d{4}-\d{2}-\d{2} 23:59:59", rng):
                            variant = "space"
                        else:
                            variant = "?"
                        if variant not in fake.ranges:
                            return self.send(400, {"code": "InvalidParameterValue", "description": "datetime"})
                        a, b = (dt.date.fromisoformat(x[:10]) for x in rng.split("/"))
                        items = [r for r in items if a <= dt.date.fromisoformat(r["LOCAL_DATE"][:10]) <= b]
                    if "LOCAL_YEAR" in q:
                        if "year" not in fake.ranges:
                            return self.send(400, {"code": "InvalidParameterValue", "description": "LOCAL_YEAR"})
                        items = [r for r in items if r["LOCAL_YEAR"] == int(q["LOCAL_YEAR"])]
                    if fake.drop_daily_field:
                        for r in items:
                            r.pop(fake.drop_daily_field, None)
                else:
                    return self.send(404, {"code": "NotFound"})
                off, lim = int(q.get("offset", 0)), min(int(q.get("limit", 10)), cap)
                page = items[off:off + lim]
                feats = [{"type": "Feature", "id": i, "properties": r,
                          "geometry": {"type": "Point", "coordinates": list(geo[off + i])} if geo else None}
                         for i, r in enumerate(page)]
                out = {"type": "FeatureCollection", "features": feats, "numberReturned": len(feats), "links": []}
                if not fake.omit_matched:
                    out["numberMatched"] = len(items)
                self.send(200, out)

        return H


@contextlib.contextmanager
def serve(fake: Fake):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), fake.handler())
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}"
    finally:
        srv.shutdown()
        srv.server_close()


def run_probe(fake: Fake, *extra: str):
    """Führt das Skript gegen den Scheinserver aus. Rückgabe (Exit-Code, Bericht oder None, Ausgabe)."""
    with serve(fake) as url, tempfile.TemporaryDirectory() as tmp:
        report = os.path.join(tmp, "r.json")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), mock.patch.object(P.time, "sleep", lambda s: None):
            code = P.main(["--api-base", url, "--today", TODAY.isoformat(), "--report", report, "--summary", "",
                           "--workers", "2", *extra])
        data = None
        if os.path.exists(report):
            with open(report, encoding="utf-8") as f:
                data = json.load(f)
        return code, data, buf.getvalue()


# =========================================================================== Tests
class ProbeAgainstFake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = synthetic_world()

    def test_full_run(self):
        fake = Fake(self.world)
        code, data, out = run_probe(fake)
        self.assertEqual(code, 0, out)
        s = data["summary"]
        self.assertEqual((s["stations_total"], s["with_daily"], s["active_candidates"], s["probed"], s["errors"]), (7, 6, 4, 4, 0))
        self.assertEqual((s["in_daily_collection"], s["not_in_daily_collection"], s["current_daily"]), (3, 1, 3))
        self.assertEqual(s["references_current"], {"1961-1990": 1, "1981-2010": 1, "1991-2020": 1})
        self.assertEqual(s["by_province"]["ON"], {"aktiv": 2, "aktuell": 2, "klimamittel_1991_2020": 1})
        self.assertEqual(s["by_province"]["QC"], {"aktiv": 1, "aktuell": 1, "klimamittel_1991_2020": 0})
        self.assertEqual(s["by_province"]["BC"], {"aktiv": 1, "aktuell": 0, "klimamittel_1991_2020": 0})
        self.assertEqual(s["has_hourly_current"], {"ja": 1, "nein": 1, "unbekannt": 1})
        self.assertEqual(s["continuation_pairs"], 1)
        self.assertEqual(s["continuation_examples"][0]["older"], "1000004")
        self.assertEqual(s["latency"]["within"], {"3": 3, "7": 3, "14": 3, "30": 3})
        self.assertEqual(s["latency"]["median_days"], 2)
        sm = s["samples"]
        self.assertEqual((sm["checked"], sm["complete"], sm["flagged_days"], sm["inverted_days"], sm["implausible_days"]), (4, 4, 6, 1, 1))
        # Monatsstatistik (Minimum aus Tmax- und Tmin-Zählung) minus fehlerfreie Tage: ALPHA 1975: 0, ALPHA 2005: 0, BRAVO: 2, ECHO: 6
        self.assertEqual((sm["monthly_minus_ok_median"], sm["monthly_minus_ok_max"]), (2, 6))
        self.assertEqual(s["flag_values"], {"MAX_TEMPERATURE_FLAG": {"E": 6},        # 5 Tage in der Stichprobe + jüngster Tag
                                            "MIN_TEMPERATURE_FLAG": {"E": 1}})
        self.assertEqual(s["variants"]["range"], "date")
        self.assertTrue(s["variants"]["range_verified"])
        rows = {r["id"]: r for r in data["stations"]}
        self.assertEqual(rows["1000001"]["latest_daily"], "2026-12-01")
        self.assertEqual(rows["1000005"]["latest_daily"], "2026-12-01")        # 02.12. ist markiert und zählt nicht
        self.assertEqual(rows["1000005"]["latency_days"], 2)
        self.assertIsNone(rows["1000003"]["latest_daily"])
        self.assertFalse(rows["1000003"]["in_daily"])
        self.assertEqual(rows["1000001"]["samples"]["old"]["year"], 1975)
        self.assertEqual(rows["1000002"]["samples"]["ref"]["year"], 2010)
        self.assertNotIn("old", rows["1000002"]["samples"])
        e = rows["1000005"]["samples"]["ref"]
        self.assertEqual((e["flagged"], e["ok_days"], e["monthly_valid_days"], e["complete"]), (6, 359, 365, True))
        a = rows["1000001"]["samples"]["ref"]
        self.assertEqual((a["missing"], a["ok_days"], a["flagged"], a["monthly_valid_days"]), (1, 364, 0, 364))
        b = rows["1000002"]["samples"]["ref"]
        self.assertEqual((b["inverted"], b["implausible"], b["ok_days"]), (1, 1, 363))
        self.assertEqual(rows["1000005"]["recent_days"]["flagged"], 1)
        self.assertEqual(rows["1000001"]["recent_days"]["ok"], 29)
        self.assertIn("Data Source: Environment and Climate Change Canada", data["licence"])
        self.assertIn("06:00 UTC", data["day_definition"])
        self.assertEqual(sorted(data["fields"]["daily"])[:2], ["CLIMATE_IDENTIFIER", "LOCAL_DATE"])
        # Höflichkeit gegenüber dem Dienst: eigener User-Agent, keine no-cache-Header, wenige Abfragen
        for _, _, raw in fake.requests:
            headers = {k.lower(): v for k, v in raw.items()}
            self.assertTrue(headers.get("user-agent", "").startswith("climate-dashboard-canada-probe"))
            self.assertNotIn("cache-control", headers)
            self.assertNotIn("pragma", headers)
        self.assertLessEqual(len(fake.requests), 3 + 25 + 15 + 4 * 6)
        self.assertTrue(all(q.get("f") == "json" for _, q, _ in fake.requests))

    def test_station_pages(self):
        fake = Fake(self.world, stations_cap=3)
        run_probe(fake)
        pages = [q for p, q, _ in fake.requests if p.endswith("climate-stations/items")]
        self.assertEqual([int(q["offset"]) for q in pages], [0, 3, 6])           # 7 Stationen in Seiten zu 3

    def test_stations_without_total(self):
        code, data, _ = run_probe(Fake(self.world, omit_matched=True, stations_cap=3))
        self.assertEqual((code, data["summary"]["stations_total"]), (0, 7))

    def test_range_variant_space_only(self):
        code, data, out = run_probe(Fake(self.world, ranges=("space",)))
        self.assertEqual(code, 0, out)
        self.assertEqual(data["summary"]["variants"]["range"], "space")
        self.assertEqual(data["summary"]["current_daily"], 3)
        self.assertEqual(data["summary"]["samples"]["checked"], 4)

    def test_range_variant_year_only(self):
        code, data, out = run_probe(Fake(self.world, ranges=("year",)))
        self.assertEqual(code, 0, out)
        self.assertEqual(data["summary"]["variants"]["range"], "year")
        self.assertEqual(data["summary"]["current_daily"], 3)
        self.assertEqual(data["summary"]["samples"]["complete"], 4)
        rows = {r["id"]: r for r in data["stations"]}
        self.assertEqual(rows["1000001"]["recent_days"]["ok"], 29)               # nur das 30-Tage-Fenster (03.11.–01.12.), nicht das ganze Jahr

    def test_ignored_datetime_is_detected(self):
        code, data, out = run_probe(Fake(self.world, ranges=("year",), ignore_datetime=True))
        self.assertEqual(code, 0, out)
        v = data["summary"]["variants"]
        self.assertEqual(v["range"], "year")
        self.assertEqual(sorted(v["ignored"]), ["date", "space"])
        self.assertEqual(data["summary"]["current_daily"], 3)

    def test_retry_after_503(self):
        fake = Fake(self.world, fail_first=("climate-monthly", "1000001"))
        code, data, out = run_probe(fake)
        self.assertEqual((code, data["summary"]["errors"]), (0, 0), out)
        self.assertTrue(fake.failed)

    def test_ineffective_filter_is_an_error(self):
        code, data, out = run_probe(Fake(self.world, ignore_filter_in=("climate-monthly",)))
        self.assertEqual(code, 1)
        self.assertEqual(data["summary"]["errors"], 4)
        self.assertTrue(all("wirkungslos" in r["error"] for r in data["stations"]))

    def test_missing_daily_field_aborts(self):
        code, data, out = run_probe(Fake(self.world, drop_daily_field="MAX_TEMPERATURE"))
        self.assertEqual(code, 2)
        self.assertEqual(data["missing"], {"daily": ["MAX_TEMPERATURE"]})
        self.assertIn("Pflichtfelder fehlen", out)

    def test_missing_station_field_aborts(self):
        code, data, out = run_probe(Fake(self.world, drop_station_field="DLY_LAST_DATE"))
        self.assertEqual(code, 2)
        self.assertIn("DLY_LAST_DATE", out)

    def test_flag_column_absent_is_reported_not_assumed(self):
        code, data, out = run_probe(Fake(self.world, drop_daily_field="MAX_TEMPERATURE_FLAG"))
        self.assertEqual(code, 0, out)
        self.assertEqual(data["summary"]["flag_columns"], [None, "MIN_TEMPERATURE_FLAG"])
        # ohne Tmax-Flag-Spalte zählt nur noch der Tag mit markiertem Tmin; der jüngste Tag von ECHO gilt dann als vollständig
        self.assertEqual(data["summary"]["samples"]["flagged_days"], 1)
        rows = {r["id"]: r for r in data["stations"]}
        self.assertEqual(rows["1000005"]["latest_daily"], "2026-12-02")

    def test_filters_and_limit(self):
        _, data, _ = run_probe(Fake(self.world), "--provinces", "on")
        self.assertEqual(data["summary"]["active_candidates"], 2)
        _, data, _ = run_probe(Fake(self.world), "--limit", "1")
        self.assertEqual(data["summary"]["probed"], 1)
        _, data, _ = run_probe(Fake(self.world), "--max-first-year", "1990")
        self.assertEqual(data["summary"]["active_candidates"], 2)               # ALPHA, CHARLIE

    def test_fresh_days_threshold(self):
        _, data, _ = run_probe(Fake(self.world), "--fresh-days", "2")           # Verzug: ALPHA 2, BRAVO 3, ECHO 2
        s = data["summary"]
        self.assertEqual(s["current_daily"], 2)
        self.assertEqual(s["by_province"]["QC"]["aktuell"], 0)
        self.assertEqual(s["references_current"]["1991-2020"], 1)
        _, data, _ = run_probe(Fake(self.world), "--fresh-days", "1")
        self.assertEqual(data["summary"]["current_daily"], 0)

    def test_unverified_date_query_is_reported(self):
        import copy
        world = copy.deepcopy(self.world)
        world["daily"] = {c: [r for r in rows if r["LOCAL_YEAR"] != 2026] for c, rows in world["daily"].items()}   # keine frischen Tage
        code, data, out = run_probe(Fake(world))
        self.assertEqual(code, 0, out)
        self.assertFalse(data["summary"]["variants"]["range_verified"])
        self.assertIn("WARNUNG", out)
        self.assertEqual(data["summary"]["current_daily"], 0)
        self.assertTrue(all(r["in_daily"] for r in data["stations"] if r["id"] != "1000003"))

    def test_report_text(self):
        code, data, out = run_probe(Fake(self.world))
        self.assertIn("## Kanada · Probeabruf ECCC MSC GeoMet (2026-12-03)", out)
        self.assertIn("Data Source: Environment and Climate Change Canada", out)
        self.assertIn("| ON | 2 | 2 | 1 |", out)
        self.assertIn("**nicht** vorhanden: 1", out)
        self.assertIn("**3** Stationen", out)

    def test_unreachable_api_exits_cleanly(self):
        buf = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(buf), mock.patch.object(P.time, "sleep", lambda s: None):
            code = P.main(["--api-base", "http://127.0.0.1:9", "--today", TODAY.isoformat(), "--summary", "",
                           "--report", os.path.join(tmp, "r.json")])
        self.assertEqual(code, 1)
        self.assertIn("Stationsverzeichnis nicht lesbar", buf.getvalue())

    def test_no_candidates(self):
        code, data, out = run_probe(Fake(self.world), "--active-days", "-1000")
        self.assertEqual(code, 1)
        self.assertIsNone(data)
        self.assertIn("keine Kandidaten", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
