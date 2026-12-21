"""Offline-Tests für den Unwetter-Outlook (kein Netz, kein ecCodes nötig)."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "unwetter_outlook"))

import build_unwetter_outlook as bo  # noqa: E402
from fields import DayAccumulator, Grid, StepFields, day_windows  # noqa: E402
from geometry import Contourer, chaikin, ring_area_km2  # noqa: E402
from hazards import level_score, neighborhood_any, probability  # noqa: E402
from places import describe  # noqa: E402

UTC = timezone.utc


class Publication(unittest.TestCase):
    def test_partial_failure_is_visible_and_success_is_published(self):
        from unittest.mock import patch
        doc = {"region": "europe"}
        with patch.object(bo, "run_region", side_effect=[doc, RuntimeError("offline")]), \
                patch.object(bo, "validate", return_value=[]), patch.object(bo, "publish") as publish:
            rc = bo.main(["--region", "europe", "--region", "central", "--outdir", "out"])
            self.assertEqual(rc, 2)
            publish.assert_called_once_with(doc, Path("out"))

    def test_ensemble_client(self):
        self.assertEqual(bo.make_source("europe", False)._client().order, ["google", "aws", "ecmwf"])
        self.assertEqual(bo.make_source("central", False).name, "icon_d2_eps")


class LevelLogic(unittest.TestCase):
    def test_score_crosses_levels_exactly_at_thresholds(self):
        rules = {"l1": 0.15, "l2": 0.40, "l3": 0.30}
        p_sev = np.array([0.0, 0.149, 0.15, 0.399, 0.40, 0.9, 0.9])
        p_ext = np.array([0.0, 0.0, 0.0, 0.5, 0.0, 0.29, 0.30])
        s = level_score(p_sev, p_ext, rules)
        levels = (s >= 1 - 1e-3).astype(int) + (s >= 2 - 1e-3) + (s >= 3 - 1e-3)
        # extreme probability alone never jumps over level 2 (Level 3 needs the Level-2 criterion)
        self.assertEqual(levels.tolist(), [0, 0, 1, 1, 2, 2, 3])

    def test_day_windows_06_to_06(self):
        w00 = day_windows(datetime(2026, 12, 15, 0, tzinfo=UTC), 3, 6)
        self.assertEqual(w00[0].start, datetime(2026, 12, 15, 6, tzinfo=UTC))
        self.assertEqual(w00[2].end, datetime(2026, 12, 18, 6, tzinfo=UTC))
        w12 = day_windows(datetime(2026, 12, 15, 12, tzinfo=UTC), 1, 6)
        self.assertEqual(w12[0].start, datetime(2026, 12, 16, 6, tzinfo=UTC))


class Neighbourhood(unittest.TestCase):
    def test_single_event_spreads_about_40_km(self):
        lats, lons = np.arange(40, 60.01, 0.25), np.arange(0, 20.01, 0.25)
        g = Grid(lats, lons)
        ev = np.zeros((1, lats.size, lons.size), bool)
        iy, ix = np.argmin(abs(lats - 50)), np.argmin(abs(lons - 10))
        ev[0, iy, ix] = True
        hit = neighborhood_any(ev, g)[0]
        ys, xs = np.where(hit)
        dy_km = np.ptp(lats[ys]) * 111.2 / 2
        dx_km = np.ptp(lons[xs]) * 111.2 * np.cos(np.radians(50)) / 2
        self.assertTrue(25 <= dy_km <= 45, dy_km)
        self.assertTrue(25 <= dx_km <= 45, dx_km)

    def test_probability_is_member_fraction(self):
        lats, lons = np.arange(45, 55.01, 0.25), np.arange(0, 10.01, 0.25)
        g = Grid(lats, lons)
        ev = np.zeros((4, lats.size, lons.size), bool)
        ev[:3, 20, 20] = True
        p = probability(ev, g, sigma_km=0)
        self.assertAlmostEqual(float(p[20, 20]), 0.75)


class Accumulation(unittest.TestCase):
    def test_daily_max_sum_and_convective_proxy(self):
        run = datetime(2026, 7, 1, 0, tzinfo=UTC)
        w = day_windows(run, 1, 6)[0]
        acc = DayAccumulator(w, 2, (3, 3))
        z = np.zeros((2, 3, 3), np.float32)
        for h in range(9, 31, 3):
            gust = z + (30.0 if h == 18 else 10.0)
            cape = z + 2000.0
            shear = z + 20.0
            precip = z + 1.0
            acc.add(StepFields(run + timedelta(hours=h), 3, gust=gust, precip=precip, cape=cape, shear=shear))
        acc.add(StepFields(run + timedelta(hours=33), 3, gust=z + 99, precip=z + 99))   # outside the window
        self.assertEqual(acc.hours_covered, 24)
        self.assertEqual(float(acc.arrays["wind_max"].max()), 30.0)
        self.assertEqual(float(acc.arrays["rain"].max()), 8.0)
        self.assertTrue(acc.arrays["thunder"].all() and acc.arrays["conv_ext"].all())


class Geometry(unittest.TestCase):
    def test_contours_are_closed_smooth_and_area_filtered(self):
        lats, lons = np.arange(40, 60.01, 0.25), np.arange(-5, 20.01, 0.25)
        LON, LAT = np.meshgrid(lons, lats)
        z = np.exp(-(((LON - 8) / 3) ** 2 + ((LAT - 50) / 2) ** 2)).astype(np.float32)
        z[5, 5] = 1.0          # speckle -> must be dropped
        c = Contourer(lons, lats, upsample=3)
        polys = c.polygons(z, 0.5, min_area_km2=6000)
        self.assertEqual(len(polys), 1)
        ring = polys[0][0]
        self.assertEqual(ring[0], ring[-1])
        self.assertTrue(c.mask_for(polys[0])[np.argmin(abs(lats - 50)), np.argmin(abs(lons - 8))])
        self.assertGreater(ring_area_km2(np.array(ring[:-1])), 50000)
        self.assertEqual(len(chaikin(np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]]), 2)), 16)

    def test_place_names(self):
        names = describe(np.array([52.5, 52.6, 52.4]), np.array([13.3, 13.5, 13.4]))
        self.assertEqual(names, ["Nordostdeutschland"])

    def test_place_names_read_naturally_in_lists(self):
        from places import _NAMES, plain_name
        self.assertEqual(plain_name("das Ionische Meer"), "Ionisches Meer")
        self.assertEqual(plain_name("den Bottnischen Meerbusen"), "Bottnischer Meerbusen")
        self.assertEqual(plain_name("die südliche Nordsee"), "südliche Nordsee")
        self.assertEqual(plain_name("den Atlantik westlich Irlands"), "Atlantik westlich Irlands")
        # keine Artikel und kein "und" innerhalb eines Namens (Aufzählungen bleiben lesbar)
        for name in _NAMES:
            self.assertNotRegex(name, r"^(die|den|das|der) |\bund das\b", name)
        self.assertNotIn("Burgund und das Rhonetal", _NAMES)
        # Ostgrönland liegt im Europa-Gebiet und braucht einen Namen
        self.assertEqual(describe(np.array([69.0, 69.3]), np.array([-23.5, -23.0])), ["Ostgrönland"])


class SyntheticEndToEnd(unittest.TestCase):
    def test_europe_document_is_publishable(self):
        now = datetime(2026, 12, 15, 7, tzinfo=UTC)
        doc = bo.run_region("europe", now, synthetic=True)
        self.assertEqual(bo.validate(doc), [])
        self.assertEqual(len(doc["days"]), 3)
        day = doc["days"][0]
        kinds = {f["properties"]["kind"] for f in day["overview"]["features"]}
        self.assertTrue({"level", "thunder"} <= kinds)
        self.assertGreaterEqual(day["max_level"], 2)
        self.assertTrue(day["text"] and day["text"][0]["areas"])
        for f in day["overview"]["features"]:
            if f["properties"]["kind"] == "level":
                self.assertTrue(f["properties"]["hazards"])
                self.assertIsNotNone(f["properties"]["label"])
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            bo.publish(doc, out)
            index = json.loads((out / "index.json").read_text())
            self.assertIn("europe", index["regions"])
            self.assertTrue((out / "europe" / "current.json").is_file())
            # never overwrite a newer real run
            real = dict(doc, synthetic=False, run="2026-12-16T00:00Z")
            bo.publish(real, out)
            with self.assertRaises(RuntimeError):
                bo.publish(dict(real, run="2026-12-15T12:00Z"), out)


class Sources(unittest.TestCase):
    def test_ecmwf_steps_cover_windows(self):
        from sources.ecmwf_ens import EcmwfEnsSource
        run = datetime(2026, 12, 15, 0, tzinfo=UTC)
        steps, bounds = EcmwfEnsSource.steps_for(run, day_windows(run, 3, 6))
        self.assertEqual(steps[0], 6)
        self.assertEqual(steps[-1], 78)
        self.assertEqual(bounds, {6, 30, 54, 78})

    def test_ecmwf_step_conversion(self):
        from sources.ecmwf_ens import EcmwfEnsSource
        src = EcmwfEnsSource({"bbox": [0, 0, 1, 1]})
        run = datetime(2026, 12, 15, 0, tzinfo=UTC)
        z = np.zeros((2, 2, 2), np.float32)
        prev = {"tp": z + 0.001, "sf": z}
        a = {"tp": z + 0.004, "sf": z + 0.002, "ptype": z + 3, "10fg": z + 20, "mucape": z, "mx2t3": z + 300}
        step = list(src._to_step(run, 12, a, prev, {12}))[0]
        self.assertAlmostEqual(float(step.precip.max()), 3.0, places=4)
        self.assertAlmostEqual(float(step.freezing.max()), 3.0, places=4)
        self.assertAlmostEqual(float(step.snow.max()), 2.0, places=4)
        self.assertAlmostEqual(float(step.tmax.max()), 26.85, places=2)

    def test_icon_regridder_keeps_maximum(self):
        from sources.icon_d2_eps import Regridder
        lat = np.array([50.0, 50.01, 50.2, 50.4])
        lon = np.array([10.0, 10.01, 10.2, 10.4])
        rg = Regridder(lat, lon, [10.0, 50.0, 10.4, 50.4], 0.1)
        out = rg(np.array([5.0, 9.0, 1.0, 2.0]))
        self.assertEqual(float(out[0, 0]), 9.0)
        self.assertEqual(float(out[2, 2]), 1.0)


if __name__ == "__main__":
    unittest.main()
