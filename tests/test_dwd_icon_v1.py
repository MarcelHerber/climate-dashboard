"""DWD Open Data v1 (natives ICON-Gitter): Pfade, Verzeichnislisten, Koordinaten, Vollständigkeit.

Die GRIB2-Nachrichten werden mit ecCodes so erzeugt, wie der DWD sie seit Dezember 2026 liefert:
unkomprimiert, Gitterdefinition 101 (unstrukturiert), Schritte in Minuten, Statistik nach PDT 4.8.
"""
import bz2
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import dwd_icon_v1 as dwd  # noqa: E402

try:
    import eccodes
except ImportError:  # pragma: no cover
    eccodes = None

CYCLE = dt.datetime(2026, 12, 14, 6, tzinfo=dt.timezone.utc)


def grib(values, cycle=CYCLE, grid=62, stat=None, start_min=0, length_min=0, end_min=None, category=(0, 0)):
    """Eine GRIB2-Nachricht wie DWD v1: unstrukturiertes Gitter, Minuten als Zeiteinheit."""
    h = eccodes.codes_grib_new_from_samples("GRIB2")
    try:
        eccodes.codes_set(h, "centre", 78)                                  # DWD (edzw): eigene Parametertabellen
        eccodes.codes_set(h, "typeOfFirstFixedSurface", 1)
        eccodes.codes_set(h, "gridDefinitionTemplateNumber", 101)
        eccodes.codes_set(h, "numberOfDataPoints", len(values))
        eccodes.codes_set(h, "numberOfGridUsed", grid)
        eccodes.codes_set(h, "numberOfGridInReference", 1)
        eccodes.codes_set(h, "dataDate", int(cycle.strftime("%Y%m%d")))
        eccodes.codes_set(h, "dataTime", cycle.hour * 100)
        eccodes.codes_set(h, "parameterCategory", category[0])
        eccodes.codes_set(h, "parameterNumber", category[1])
        if stat is None:
            eccodes.codes_set(h, "stepUnits", "m")
            eccodes.codes_set(h, "forecastTime", end_min or 0)
        else:
            eccodes.codes_set(h, "productDefinitionTemplateNumber", 8)
            eccodes.codes_set(h, "typeOfStatisticalProcessing", {"max": 2, "min": 3, "accum": 1}[stat])
            eccodes.codes_set(h, "stepUnits", "m")
            eccodes.codes_set(h, "forecastTime", start_min)
            eccodes.codes_set(h, "indicatorOfUnitForTimeRange", 0)
            eccodes.codes_set(h, "lengthOfTimeRange", length_min)
        eccodes.codes_set_values(h, np.asarray(values, dtype=float))
        return eccodes.codes_get_message(h)
    finally:
        eccodes.codes_release(h)


def listing(hours, quarter=False):
    names = [f"PT{h:03d}H00M.grib2" for h in hours]
    if quarter:
        names += [f"PT{h:03d}H{m:02d}M.grib2" for h in hours for m in (15, 30, 45)]
    return "".join(f'<a href="{n}">{n}</a>      14-Dec-2026 08:00  123\n' for n in names).encode()


class PathTests(unittest.TestCase):
    def test_url_layout_matches_dwd_v1(self):
        self.assertEqual(dwd.url_for("icon-eu", "TMAX_2M", CYCLE, 6),
                         "https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/TMAX_2M/r/2026-12-14T06:00/s/PT006H00M.grib2")
        self.assertEqual(dwd.url_for("icon-d2", "RAIN_GSP", CYCLE, 1, 15)[-15:], "PT001H15M.grib2")

    def test_listing_counts_only_full_hours_and_reports_gaps(self):
        pages = {dwd.run_url("icon-eu", "VMAX_10M", CYCLE): listing(range(0, 121), quarter=True),
                 dwd.run_url("icon-eu", "TOT_PREC", CYCLE): listing(list(range(0, 79)) + list(range(81, 118, 3)))}
        fetch = pages.get
        self.assertEqual(dwd.list_steps("icon-eu", "VMAX_10M", CYCLE, fetch), list(range(121)))
        gaps = dwd.missing_steps("icon-eu", CYCLE, {"VMAX_10M": [120], "TOT_PREC": [78, 120], "TMAX_2M": [6]}, fetch)
        self.assertEqual(gaps, {"TOT_PREC": [120], "TMAX_2M": [6]})

    def test_main_cycles_step_back_from_last_completed_term(self):
        now = dt.datetime(2026, 12, 14, 13, 40, tzinfo=dt.timezone.utc)
        self.assertEqual([c.hour for c in dwd.main_cycles(now, 6, 3)], [6, 0, 18])
        self.assertEqual([c.hour for c in dwd.main_cycles(now, 3, 2)], [9, 6])

    def test_payload_accepts_plain_and_legacy_bz2_and_rejects_truncated(self):
        raw = b"GRIB" + bytes(40) + b"7777"
        self.assertEqual(dwd.payload(raw), raw)
        self.assertEqual(dwd.payload(bz2.compress(raw)), raw)
        for bad in (raw[:-2], b"<html>404</html>", None):
            with self.assertRaises(ValueError):
                dwd.payload(bad)
        self.assertFalse(dwd.is_complete_grib(raw[:-1]))

    def test_window_coverage(self):
        self.assertTrue(dwd.covered([(0, 1), (1, 2), (2, 6)], 0, 6))
        self.assertTrue(dwd.covered([(0, 3), (0, 6)], 0, 6))            # Tmax: Maximum seit dem letzten 6-h-Termin
        self.assertFalse(dwd.covered([(0, 1), (2, 6)], 0, 6))
        self.assertFalse(dwd.covered([(0, 5)], 0, 6))
        self.assertFalse(dwd.covered([], 0, 6))


@unittest.skipIf(eccodes is None, "ecCodes fehlt")
class GribTests(unittest.TestCase):
    def setUp(self):
        dwd.reset_cache()
        rng = np.random.default_rng(1)
        self.lat = rng.uniform(30, 70, 3000)
        self.lon = rng.uniform(-20, 40, 3000)
        self.server = {dwd.url_for("icon-eu", "CLAT", CYCLE, 0): grib(self.lat, category=(191, 1)),
                       dwd.url_for("icon-eu", "CLON", CYCLE, 0): grib(self.lon, category=(191, 2))}
        self.calls = []

    def fetch(self, url):
        self.calls.append(url)
        return self.server.get(url)

    def test_minute_steps_and_statistics(self):
        raw = grib(np.full(3000, 280.0), stat="max", start_min=360, length_min=360)
        with dwd.open_message(raw) as h:
            self.assertEqual(dwd.normalize_steps(h), (6.0, 12.0))
            self.assertEqual(int(eccodes.codes_get(h, "endStep")), 12)      # alte int()-Aufrufe funktionieren weiter
            self.assertEqual(str(eccodes.codes_get(h, "stepType")), "max")
            self.assertEqual(dwd.message_cycle(h), CYCLE)

    def test_bitmap_cells_become_nan(self):
        h = eccodes.codes_grib_new_from_samples("GRIB2")
        try:
            eccodes.codes_set(h, "gridDefinitionTemplateNumber", 101)
            eccodes.codes_set(h, "numberOfDataPoints", 5)
            eccodes.codes_set(h, "bitmapPresent", 1)
            eccodes.codes_set_values(h, np.array([1.0, 9999.0, 3.0, 9999.0, 5.0]))
            raw = eccodes.codes_get_message(h)
        finally:
            eccodes.codes_release(h)
        with dwd.open_message(raw) as handle:
            np.testing.assert_array_equal(np.isnan(dwd.values(handle)), [False, True, False, True, False])

    def test_coordinates_from_clat_clon_cached_per_run(self):
        raw = grib(np.full(3000, 1.0))
        with dwd.open_message(raw) as h:
            lat, lon = dwd.coordinates_for(h, "icon-eu", self.fetch)
        with dwd.open_message(raw) as h:
            dwd.coordinates_for(h, "icon-eu", self.fetch)
        np.testing.assert_allclose(lat, self.lat, atol=1e-4)               # GRIB-Packungsgenauigkeit
        np.testing.assert_allclose(lon, self.lon, atol=1e-4)
        self.assertEqual(len(self.calls), 2)                                 # nur einmal je Lauf geladen

    def test_coordinates_refuse_wrong_grid_or_missing_fields(self):
        with dwd.open_message(grib(np.zeros(2999))) as h:
            with self.assertRaisesRegex(RuntimeError, "passt nicht"):
                dwd.coordinates_for(h, "icon-eu", self.fetch)
        dwd.reset_cache()
        with dwd.open_message(grib(np.zeros(3000), grid=47)) as h:
            with self.assertRaisesRegex(RuntimeError, "Gitter 47"):
                dwd.coordinates_for(h, "icon-eu", self.fetch)
        dwd.reset_cache()
        del self.server[dwd.url_for("icon-eu", "CLON", CYCLE, 0)]
        with dwd.open_message(grib(np.zeros(3000))) as h:
            with self.assertRaisesRegex(RuntimeError, "CLON fehlt"):
                dwd.coordinates_for(h, "icon-eu", self.fetch)

    def test_coordinates_in_radians_are_refused(self):
        self.server[dwd.url_for("icon-eu", "CLAT", CYCLE, 0)] = grib(np.deg2rad(self.lat), category=(191, 1))
        self.server[dwd.url_for("icon-eu", "CLON", CYCLE, 0)] = grib(np.deg2rad(self.lon), category=(191, 2))
        with dwd.open_message(grib(np.zeros(3000))) as h:
            with self.assertRaisesRegex(RuntimeError, "nicht in Grad"):
                dwd.coordinates_for(h, "icon-eu", self.fetch)


@unittest.skipIf(eccodes is None, "ecCodes fehlt")
def write_mosmix(root, issue, first, hours, foggy):
    """Synthetic mosmix-data layout: manifest.json + maps/visibility/<UTC-Tag>.json, 120 stations.

    foggy maps station index -> {hour offset from CYCLE: visibility in km}; all other values are 10 km.
    """
    root = Path(root)
    stations = [{"id": f"{i:05d}", "name": f"S{i:03d}", "lat": 50.0 + i * 0.01, "lon": 8.0 + i * 0.01} for i in range(120)]
    frames, days = [], {}
    for k in range(hours):
        valid = first + dt.timedelta(hours=k)
        offset = int((valid - CYCLE).total_seconds() // 3600)
        values = [foggy.get(i, {}).get(offset, 10.0) for i in range(len(stations))]
        day = valid.strftime("%Y-%m-%d")
        days.setdefault(day, []).append(values)
        frames.append({"key": valid.isoformat(), "valid": valid.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                       "path": f"maps/visibility/{day}.json", "slot": len(days[day]) - 1})
    (root / "maps" / "visibility").mkdir(parents=True)
    for day, values in days.items():
        (root / "maps" / "visibility" / f"{day}.json").write_text(json.dumps({"mode": "visibility", "values": values}))
    (root / "manifest.json").write_text(json.dumps({
        "product": "DWD MOSMIX-L", "issue_time": issue.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "bounds": [5.45, 47.15, 15.55, 55.15], "stations": stations, "modes": {"visibility": frames}}))
    return root


class HazardsV1Tests(unittest.TestCase):
    """Ganzer ICON-EU-Gefahrenlauf gegen einen nachgebildeten DWD-v1-Server."""

    def setUp(self):
        import importlib
        dwd.reset_cache()
        self.mod = importlib.import_module("update_icon_eu_hazards")
        rng = np.random.default_rng(3)
        n = 4000
        lat, lon = rng.uniform(30, 70, n), rng.uniform(-20, 40, n)
        hourly = list(range(0, 79)) + list(range(81, 121, 3))
        files, pages = {}, {}

        def put(param, hours, make):
            pages[dwd.run_url("icon-eu", param, CYCLE)] = listing(hours)
            for h in hours:
                files[dwd.url_for("icon-eu", param, CYCLE, h)] = make(h)

        put("CLAT", [0], lambda h: grib(lat, category=(191, 1)))
        put("CLON", [0], lambda h: grib(lon, category=(191, 2)))
        put("VMAX_10M", range(0, 121), lambda h: grib(np.full(n, 30.0 if h == 30 else 10.0), stat="max",
                                                    start_min=max(h - 1, 0) * 60, length_min=60 if h else 0))
        put("TOT_PREC", hourly, lambda h: grib(np.full(n, 0.5 * h), stat="accum", start_min=0, length_min=h * 60))
        for p in ("SNOW_GSP", "SNOW_CON"):
            put(p, hourly, lambda h: grib(np.zeros(n), stat="accum", start_min=0, length_min=h * 60))
        block = lambda h: (h - 1) // 6 * 6 if h else 0                                      # Maximum seit letztem 6-h-Termin
        put("TMAX_2M", hourly, lambda h: grib(np.full(n, 300.0), stat="max", start_min=block(h) * 60, length_min=(h - block(h)) * 60))
        put("TMIN_2M", hourly, lambda h: grib(np.full(n, 270.0), stat="min", start_min=block(h) * 60, length_min=(h - block(h)) * 60))
        self.files, self.pages = files, pages

    def run_build(self, out, mosmix=None):
        def get(url, retries=2, timeout=30, **_):
            return self.pages.get(url)
        with patch.object(self.mod, "request_bytes", side_effect=lambda url, retries=3: self.files.get(url)), \
             patch.object(dwd, "http_get", side_effect=get):
            now = CYCLE + dt.timedelta(hours=7)
            cycle = self.mod.choose_cycle(now)
            self.mod.build(cycle, out / "current.json", mosmix)
            return cycle

    def test_complete_run_publishes_all_windows_and_marks_missing_visibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertEqual(self.run_build(out), CYCLE)
            doc = json.loads((out / "current.json").read_text())
            self.assertEqual(len(doc["periods"]), 5)
            self.assertEqual(doc["source"]["steps"]["VMAX_10M"], 121)
            self.assertIn("VIS", doc["unavailable"]["fog"])
            for period in doc["periods"]:
                self.assertTrue(period["layers"]["wind"] and period["layers"]["rain"] and period["layers"]["heat"])
                self.assertIsNone(period["layers"]["fog"])
                self.assertEqual(period["samples"]["wind"], 24)                    # stündliche Böen bis +120 h
            six = json.loads((out / "current_6h.json").read_text())
            self.assertEqual(six["periods"][5]["samples"]["wind"], 6)              # +30..+36

    def test_mosmix_fog_points_fill_the_missing_visibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            mosmix = write_mosmix(out / "mosmix", issue=CYCLE - dt.timedelta(hours=3), first=CYCLE + dt.timedelta(hours=1),
                                  hours=126, foggy={0: {3: 0.3, 30: 0.0}, 1: {3: 0.6}})
            self.run_build(out, mosmix)
            doc = json.loads((out / "current.json").read_text())
            self.assertNotIn("fog", doc["unavailable"])
            self.assertEqual(doc["fog_source"]["stations"], 120)
            self.assertIn("nur Deutschland", doc["notes"]["fog"].replace("außerhalb Deutschlands", "nur Deutschland"))
            first, second = doc["periods"][0], doc["periods"][1]
            self.assertIsNone(first["layers"]["fog"])                              # Punkte statt Raster
            self.assertEqual(first["points"]["fog"], [[50.0, 8.0, 300, "S000"]])    # 600 m zählt nicht
            self.assertEqual(second["points"]["fog"], [[50.0, 8.0, 0, "S000"]])
            self.assertEqual(first["samples"]["fog"], 24)
            six = json.loads((out / "current_6h.json").read_text())
            self.assertEqual(six["periods"][0]["points"]["fog"][0][2], 300)
            self.assertEqual(six["periods"][1]["points"]["fog"], [])

    def test_mosmix_coverage_age_and_missing_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            late = write_mosmix(Path(tmp) / "late", issue=CYCLE + dt.timedelta(hours=3),
                                first=CYCLE + dt.timedelta(hours=4), hours=30, foggy={})
            result, reason = self.mod.mosmix_fog_points(late, CYCLE)
            self.assertIsNone(reason)
            self.assertEqual(result["windows"][0]["hours"], 3)                     # +4..+6 von 0..6 h
            none = write_mosmix(Path(tmp) / "none", issue=CYCLE + dt.timedelta(hours=7),
                                first=CYCLE + dt.timedelta(hours=8), hours=30, foggy={})
            result, _ = self.mod.mosmix_fog_points(none, CYCLE)
            self.assertEqual(result["windows"][0], {"points": None, "hours": 0})   # keine Aussage statt Entwarnung
            self.assertEqual(result["windows"][1]["points"], [])                   # +8..+12 vorhanden, kein Nebel
            old = write_mosmix(Path(tmp) / "old", issue=CYCLE - dt.timedelta(hours=40),
                               first=CYCLE - dt.timedelta(hours=39), hours=60, foggy={})
            self.assertIsNone(self.mod.mosmix_fog_points(old, CYCLE)[0])
            self.assertIn("passt nicht", self.mod.mosmix_fog_points(old, CYCLE)[1])
            self.assertIsNone(self.mod.mosmix_fog_points(Path(tmp) / "fehlt", CYCLE)[0])

    def test_without_mosmix_fog_stays_marked_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.run_build(out, out / "fehlt")
            doc = json.loads((out / "current.json").read_text())
            self.assertIn("VIS", doc["unavailable"]["fog"])
            self.assertIn("MOSMIX-Daten nicht lesbar", doc["unavailable"]["fog"])
            self.assertIsNone(doc["fog_source"])
            self.assertEqual(doc["periods"][0]["points"], {})

    def test_gap_in_gusts_fails_instead_of_publishing(self):
        del self.files[dwd.url_for("icon-eu", "VMAX_10M", CYCLE, 100)]
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, r"wind \+96\.\.\+120"):
                self.run_build(Path(tmp))
            self.assertFalse((Path(tmp) / "current.json").exists())                 # alter Stand bleibt stehen

    def test_incomplete_run_is_skipped_for_previous_complete_run(self):
        previous = CYCLE - dt.timedelta(hours=6)
        url = dwd.run_url("icon-eu", "TOT_PREC", CYCLE)
        self.pages[url] = listing(range(0, 60))
        with patch.object(dwd, "http_get", side_effect=lambda u, **_: self.pages.get(u)):
            with self.assertRaisesRegex(RuntimeError, "Kein vollständiger"):
                self.mod.choose_cycle(CYCLE + dt.timedelta(hours=7))
        self.assertNotEqual(previous, CYCLE)


if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(eccodes is None, "ecCodes fehlt")
class ScriptDecodeTests(unittest.TestCase):
    """Jedes umgestellte Skript liest v1-Nachrichten samt Koordinaten aus CLAT/CLON desselben Laufs."""

    def setUp(self):
        dwd.reset_cache()
        rng = np.random.default_rng(5)
        self.n = 120000                                                     # Skripte verlangen > 100 000 Punkte
        self.lat, self.lon = rng.uniform(45, 56, self.n), rng.uniform(4, 17, self.n)
        self.server = {}
        for model, grid in (("icon-eu", 62), ("icon-d2", 47)):
            self.server[dwd.url_for(model, "CLAT", CYCLE, 0)] = grib(self.lat, grid=grid, category=(191, 1))
            self.server[dwd.url_for(model, "CLON", CYCLE, 0)] = grib(self.lon, grid=grid, category=(191, 2))

    def serve(self, url, *args, **kwargs):
        if url not in self.server:
            raise RuntimeError("HTTP 404: " + url)
        return self.server[url]

    def test_europe_labs(self):
        import build_europe_tmax_lab as tx
        import build_europe_tmin_lab as tn
        with patch.object(tx, "request_bytes", side_effect=self.serve):
            lat, lon, temp = tx.parse_icon(grib(np.full(self.n, 293.15), stat="max", start_min=360, length_min=360), 12)
            self.assertEqual(len(lat), self.n)
            self.assertAlmostEqual(float(np.mean(temp)), 20.0, places=2)
            with self.assertRaisesRegex(RuntimeError, "unerwartetes Intervall"):
                tx.parse_icon(grib(np.full(self.n, 293.15), stat="max", start_min=540, length_min=180), 12)
        with patch.object(tn, "request_bytes", side_effect=self.serve):
            lat, lon, temp = tn.parse_icon(grib(np.full(self.n, 268.15), stat="min", start_min=720, length_min=360), 18)
            self.assertAlmostEqual(float(np.mean(temp)), -5.0, places=2)

    def test_icon_eu_cloud_film(self):
        import build_icon_eu_cloud_film as film
        with patch.object(film, "request_data", side_effect=self.serve):
            lat, lon, values, name, unit, end = film.decode_grib(grib(np.full(self.n, 55.0), end_min=180, category=(6, 1)))
        self.assertEqual((len(lat), unit, end), (self.n, "%", 3.0))

    def test_icon_d2_cloud_and_precip(self):
        import build_icon_d2_cloud_film as clouds
        import build_icon_d2_precip_film as precip
        with patch.object(clouds, "retrieve", side_effect=self.serve):
            lat, lon, values, grid = clouds.decode(grib(np.full(self.n, 40.0), grid=47, category=(6, 1)))
        self.assertEqual((len(lat), grid), (self.n, "unstructured_grid"))
        with patch.object(precip, "retrieve", side_effect=self.serve):
            lat, lon, values, grid = precip.decode_precip(
                grib(np.full(self.n, 1.5), grid=47, stat="accum", start_min=0, length_min=120, category=(1, 52)))
        self.assertEqual(grid, "unstructured_grid")
        with patch.object(precip, "retrieve", side_effect=self.serve):
            with self.assertRaisesRegex(ValueError, "nicht seit Modellstart"):
                precip.decode_precip(grib(np.full(self.n, 1.5), grid=47, stat="accum", start_min=60, length_min=60,
                                          category=(1, 52)))

    def test_germany_lab_reads_exact_intervals(self):
        import build_germany_temperature_lab as lab
        self.server[lab.url(CYCLE, 18, "tmax")] = grib(np.full(self.n, 285.15), grid=47, stat="max",
                                                       start_min=720, length_min=360)
        with patch.object(lab.tx, "request_bytes", side_effect=self.serve):
            start, lat, lon, values = lab.read_field(CYCLE, 18, "tmax")
        self.assertEqual((start, len(lat)), (12, self.n))
        self.assertAlmostEqual(float(np.mean(values)), 12.0, places=2)


class NoLegacyPathsTest(unittest.TestCase):
    def test_no_script_uses_the_removed_dwd_layout(self):
        legacy = ("/weather/nwp/icon-eu/grib", "/weather/nwp/icon-d2/grib", "/weather/nwp/icon/grib",
                  "/weather/lib/cdo/", "regular-lat-lon_single-level")
        offenders = []
        files = list((ROOT / "scripts").glob("*.py")) + list(ROOT.glob("*.html")) + list(ROOT.glob("*.js"))
        for path in [f for f in files if f.name != "dwd_icon_v1.py"]:                # beschreibt die alte Struktur
            text = path.read_text(encoding="utf-8", errors="ignore")
            offenders += [f"{path.name}: {needle}" for needle in legacy if needle in text]
        self.assertEqual(offenders, [])
