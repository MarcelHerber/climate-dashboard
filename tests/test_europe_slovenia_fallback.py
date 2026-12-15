"""Europa-Stationsrekorde: ARSO-Koordinatenrückfall und Schutz fremder Ausgabeverzeichnisse.

Seit Anfang Dezember 2026 liefert das ARSO-GIS-Portal nur eine Wartungsseite (HTTP 503 bzw. HTML statt JSON).
Die Stationsdaten selbst kommen weiter an; ohne Koordinaten brach aber der gesamte Europa-Lauf ab.
Zuvor scheiterten Läufe beim Commit, weil die Ausgabe vorab komplett gelöscht wurde – samt der
DWD-Tageskarte (europe_stations/dwd_daily_map), die ein anderer Workflow pflegt.
"""
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import update_europe_station_records_all_sources as app  # noqa: E402

PUBLISHED = ROOT / "europe_stations" / "index.json"


def maintenance_page(*_args, **_kwargs):
    raise urllib.error.HTTPError("https://gis.arso.gov.si/", 503, "Service Unavailable", {}, io.BytesIO(b""))


@unittest.skipUnless(PUBLISHED.is_file(), "veröffentlichte Europa-Ausgabe fehlt")
class PublishedFallbackTests(unittest.TestCase):
    def test_published_coordinates_reproduce_the_published_stations(self):
        metadata = app._slovenia_metadata_from_published(PUBLISHED)
        self.assertEqual(len(metadata), 73)
        self.assertNotIn("346", metadata)
        stations = app.slovenia_metadata_to_meta(metadata)
        published = {row["id"]: row for row in json.loads(PUBLISHED.read_text(encoding="utf-8"))["stations"]
                     if row.get("source") == app.slovenia_hist.SOURCE}
        self.assertEqual(set(stations), set(published))
        for sid, meta in stations.items():
            row = published[sid]
            self.assertEqual((meta.lat, meta.lon, meta.elev, meta.name),
                             (row["lat"], row["lon"], row["elevation"], row["name"]), sid)


class FallbackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.rows = [{"source": app.slovenia_hist.SOURCE, "source_id": f"{i:03d}", "name": f"S{i}",
                      "lat": 46.0 + i / 1000, "lon": 14.5, "elevation": 300.0} for i in range(1, 74)]
        self.index = self.tmp / "index.json"
        self.index.write_text(json.dumps({"stations": self.rows}), encoding="utf-8")
        self.cache = self.tmp / "cache"

    def run_with(self, loader):
        with patch.object(app, "_load_slovenia_map_metadata", loader):
            return app._slovenia_map_metadata_with_fallback(self.cache, self.index)

    def test_gis_maintenance_page_is_reported_as_unavailable(self):
        with patch.object(app.slovenia_hist, "load_inventory", return_value=({}, "x")), \
             patch.object(app.slovenia_meta, "load_agromet_metadata", return_value=([], [])), \
             patch.object(app.slovenia_meta, "load_gis_rows", side_effect=maintenance_page):
            with self.assertRaises(app.SloveniaMetadataUnavailable):
                app._load_slovenia_map_metadata()
        html = json.JSONDecodeError("Expecting value", "<html>Nekateri deli GIS portala ...", 0)
        with patch.object(app.slovenia_hist, "load_inventory", return_value=({}, "x")), \
             patch.object(app.slovenia_meta, "load_agromet_metadata", return_value=([], [])), \
             patch.object(app.slovenia_meta, "load_gis_rows", side_effect=html):
            with self.assertRaises(app.SloveniaMetadataUnavailable):
                app._load_slovenia_map_metadata()

    def test_outage_uses_published_coordinates(self):
        def unavailable():
            raise app.SloveniaMetadataUnavailable("HTTPError: 503")
        metadata, origin = self.run_with(unavailable)
        self.assertEqual(len(metadata), 73)
        self.assertIn("veröffentlichten Ausgabe", origin)

    def test_successful_fetch_is_kept_and_preferred_later(self):
        fresh = {f"{i:03d}": {"lat": 46.2, "lon": 14.9, "elevation_m": 500.0, "name": f"N{i}"} for i in range(1, 74)}
        metadata, origin = self.run_with(lambda: fresh)
        self.assertEqual(metadata, fresh)
        self.assertIn("aktueller Abruf", origin)
        self.assertTrue((self.cache / app.SLOVENIA_METADATA_LAST_GOOD).is_file())

        def unavailable():
            raise app.SloveniaMetadataUnavailable("HTTPError: 503")
        metadata, origin = self.run_with(unavailable)
        self.assertEqual(metadata, fresh)
        self.assertIn("letzten erfolgreichen Abruf", origin)

    def test_changed_inventory_still_stops_the_run(self):
        def changed():
            raise RuntimeError("ARSO-Inventar hat 75 statt 74 IDs.")
        with self.assertRaises(RuntimeError) as stop:
            self.run_with(changed)
        self.assertNotIsInstance(stop.exception, app.SloveniaMetadataUnavailable)
        self.assertIn("75 statt 74", str(stop.exception))

    def test_incomplete_or_invalid_fallbacks_are_rejected(self):
        def unavailable():
            raise app.SloveniaMetadataUnavailable("HTTPError: 503")
        for rows in (self.rows[:-1],
                     self.rows[:-1] + [dict(self.rows[0], source_id="346")],
                     [dict(self.rows[0], lat=None)] + self.rows[1:]):
            self.index.write_text(json.dumps({"stations": rows}), encoding="utf-8")
            with self.assertRaises(RuntimeError) as stop:
                self.run_with(unavailable)
            self.assertIn("kein geprüfter Vorstand", str(stop.exception))


class OutputReplacementTests(unittest.TestCase):
    def test_foreign_daily_map_survives_and_stale_files_go(self):
        tmp = Path(tempfile.mkdtemp())
        out, stage = tmp / "europe_stations", tmp / "europe_stations.staging"
        (out / "dwd_daily_map" / "calendar").mkdir(parents=True)
        (out / "dwd_daily_map" / "calendar" / "12-14.json.gz").write_bytes(b"dwd")
        (out / "calendar").mkdir()
        (out / "calendar" / "02-30.json.gz").write_bytes(b"alt")
        (out / "index.json").write_text('{"alt": true}', encoding="utf-8")
        (stage / "calendar").mkdir(parents=True)
        (stage / "calendar" / "12-31.json.gz").write_bytes(b"neu")
        (stage / "index.json").write_text('{"neu": true}', encoding="utf-8")
        app._replace_output(out, stage)
        self.assertEqual((out / "dwd_daily_map" / "calendar" / "12-14.json.gz").read_bytes(), b"dwd")
        self.assertEqual([p.name for p in (out / "calendar").iterdir()], ["12-31.json.gz"])
        self.assertEqual(json.loads((out / "index.json").read_text()), {"neu": True})
        self.assertFalse(stage.exists())

    def test_staging_must_not_bring_its_own_daily_map(self):
        tmp = Path(tempfile.mkdtemp())
        out, stage = tmp / "europe_stations", tmp / "europe_stations.staging"
        (stage / "dwd_daily_map").mkdir(parents=True)
        with self.assertRaises(RuntimeError):
            app._replace_output(out, stage)


if __name__ == "__main__":
    unittest.main()
