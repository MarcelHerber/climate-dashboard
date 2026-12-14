"""Zusammenführung der jährlichen Extremwerte: neue Tage übernehmen, nie auf einen älteren Stand zurückfallen."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "merge_dwd_annual_wind_extremes.py"
FILES = ("dwd_annual_extremes_stage1.json", "dwd_annual_wind_extremes.json", "dwd_annual_extremes.json")


class MergeAnnualExtremesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "data").mkdir()
        for name in FILES:
            shutil.copy(ROOT / "data" / name, self.tmp / "data" / name)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_merge(self):
        return subprocess.run([sys.executable, str(SCRIPT)], cwd=self.tmp, capture_output=True, text=True)

    def load(self, name):
        return json.loads((self.tmp / "data" / name).read_text(encoding="utf-8"))

    def test_merged_file_reaches_stage1_and_wind_dates(self):
        result = self.run_merge()
        self.assertEqual(result.returncode, 0, result.stderr[-500:])
        merged = self.load("dwd_annual_extremes.json")
        self.assertEqual(merged["data_through"], self.load("dwd_annual_extremes_stage1.json")["data_through"])
        self.assertEqual(merged["wind_data_through"], self.load("dwd_annual_wind_extremes.json")["data_through"])

    def test_older_inputs_never_replace_newer_published_file(self):
        self.assertEqual(self.run_merge().returncode, 0)
        before = (self.tmp / "data" / "dwd_annual_extremes.json").read_bytes()
        stage1 = self.load("dwd_annual_extremes_stage1.json")
        stage1["data_through"] = "2000-01-01"
        (self.tmp / "data" / "dwd_annual_extremes_stage1.json").write_text(json.dumps(stage1), encoding="utf-8")
        result = self.run_merge()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("älter als veröffentlichter Stand", result.stdout + result.stderr)
        self.assertEqual((self.tmp / "data" / "dwd_annual_extremes.json").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
