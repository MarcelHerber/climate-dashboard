import calendar
import json
import tempfile
import unittest
from pathlib import Path

from scripts.stage_station_precip import stage_rr_months


class StageStationPrecipTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.site = self.root / "_site"
        self.site.mkdir()
        self.index = {"ready": True, "current_year": 2026,
                      "data_through": "2026-02-02",
                      "current_files": ["station_precip_current/01.json", "station_precip_current/02.json"]}
        self.write(self.site / "station_precip_index.json", self.index)
        for month, rel in enumerate(self.index["current_files"], 1):
            self.write(self.root / rel, {"year": 2026, "month": month,
                       "data_through": "2026-02-02",
                       "stations": {"00023": [0.0] * calendar.monthrange(2026, month)[1]}})

    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")

    def test_all_referenced_files_are_published_at_exact_urls(self):
        self.assertEqual(stage_rr_months(self.root, self.site), 2)
        for rel in self.index["current_files"]:
            self.assertEqual((self.root / rel).read_bytes(), (self.site / rel).read_bytes())

    def test_missing_month_is_a_build_error(self):
        (self.root / self.index["current_files"][-1]).unlink()
        with self.assertRaisesRegex(FileNotFoundError, "02.json"):
            stage_rr_months(self.root, self.site)
        self.assertFalse((self.site / self.index["current_files"][0]).exists())

    def test_mixed_snapshot_is_a_build_error(self):
        rel = self.index["current_files"][-1]
        path = self.root / rel
        doc = json.loads(path.read_text())
        doc["data_through"] = "2026-02-01"
        self.write(path, doc)
        with self.assertRaisesRegex(ValueError, "Stationsindex"):
            stage_rr_months(self.root, self.site)

    def test_index_must_list_every_elapsed_month(self):
        self.index["current_files"].pop()
        self.write(self.site / "station_precip_index.json", self.index)
        with self.assertRaisesRegex(ValueError, "Monatsdateien"):
            stage_rr_months(self.root, self.site)
