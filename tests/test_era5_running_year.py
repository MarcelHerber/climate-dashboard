import sys
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from era5_running_year import load_totals, year_fields
from expose_era5_running_month import expose_running


class RunningYearTests(unittest.TestCase):
    def test_calendar_and_cache(self):
        requests = []
        grid = np.array([1.0])
        def request(client, years, months, path, label):
            requests.append((years, months))
        def read(path):
            years, months = requests[-1]
            return grid, grid, {(y, m): (np.array([[float(m)]]), np.array([[10.]]))
                                for y in years for m in months}
        with TemporaryDirectory() as folder:
            def totals(end):
                return load_totals(None, end, grid, grid, cache_dir=Path(folder),
                                   ref_years=list(range(1991, 2021)), request=request,
                                   read=read, force=False)
            january = date(2027, 1, 4)
            self.assertEqual(year_fields(january, (5, 3, 10, 12), totals(january)), (5, 3, 10, 12))
            self.assertEqual(requests, [])
            march = date(2024, 3, 5)
            t, ref, p, ref_p = year_fields(march, (5, 4, 6, 8), totals(march))
            self.assertAlmostEqual(t.item(), (31 + 2*29 + 5*5) / 65)
            self.assertAlmostEqual(ref.item(), (31*30 + 2*(28*30+8) + 4*5*30) / (64*30+8))
            self.assertEqual(p.item(), 26)
            self.assertEqual(ref_p.item(), 28)
            totals(date(2024, 3, 6))
            self.assertEqual(len(requests), 4)
            self.assertEqual(totals(date(2026, 12, 21))[2], 334)
            self.assertEqual(totals(date(2026, 12, 31))[4].item(), 110*30)

    def test_no_incomplete_year(self):
        with self.assertRaises(ValueError):
            year_fields(date(2026, 12, 21), (0, 0, 0, 0), (0, 0, 303, 0, 0, 0, 30))

    def test_index(self):
        period = dict(id="running_year", date_start="2026-01-01", date_end="2026-12-21")
        running = dict(ready=True, data_through="2026-12-21",
                       periods={"running_month": {}, "running_year": period})
        index = expose_running({}, running)
        self.assertTrue(index["periods"]["running_year"]["running_only"])
        period["date_start"] = "2025-01-01"
        with self.assertRaises(ValueError):
            expose_running({}, running)
        del running["periods"]["running_year"]
        self.assertNotIn("running_year", expose_running(index, running)["periods"])
