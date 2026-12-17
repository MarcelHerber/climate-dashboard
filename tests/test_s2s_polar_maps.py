import json
import math
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_s2s_polar_maps as m  # noqa: E402

CYCLE = datetime(2026, 12, 15, tzinfo=timezone.utc)
P = m.LATS.size * m.LONS.size


def points(lon_start=-180.0, lon_end=180.0):
    """1,5°-Gitter wie vom Server: Längen −180…180 (doppelte Naht), Breiten 90…15."""
    lats = np.arange(90, 15 - 1e-6, -1.5)
    lons = np.arange(lon_start, lon_end + 1e-6, 1.5)
    lat2, lon2 = np.meshgrid(lats, lons, indexing="ij")
    return lat2.ravel(), lon2.ravel()


def truth_coef(seed=1):
    rng = np.random.default_rng(seed)
    k = 1 + 2 * m.HARMONICS
    t = np.zeros((k, P)); z = np.zeros((k, P))
    t[0] = 210 + rng.normal(0, 3, P); z[0] = 30500 + rng.normal(0, 200, P)
    t[1:] = rng.normal(0, 4, (k - 1, P)); z[1:] = rng.normal(0, 150, (k - 1, P))
    return t, z


def year_fields(year, coef_t, coef_z, noise=0.0, seed=0):
    days = [date(year, 1, 1) + timedelta(days=i) for i in range(366 if year % 4 == 0 else 365)]
    x = m.basis(days)
    rng = np.random.default_rng(seed + year)
    t = x @ coef_t + rng.normal(0, noise, (len(days), P))
    z = x @ coef_z + rng.normal(0, noise * 40, (len(days), P))
    return days, t, z


class GridTests(unittest.TestCase):
    def test_basis_starts_each_year_at_zero_phase(self):
        b = m.basis([date(2021, 1, 1), date(2024, 12, 31), date(2023, 7, 2)])
        self.assertEqual(b.shape, (3, 9))
        np.testing.assert_allclose(b[0], [1, 1, 0, 1, 0, 1, 0, 1, 0], atol=1e-12)
        self.assertAlmostEqual(b[1][1], math.cos(2 * math.pi * 365 / 366))   # Schaltjahr
        self.assertAlmostEqual(b[2][1], math.cos(2 * math.pi * 182 / 365), places=12)

    def test_seam_duplicates_and_order_are_handled(self):
        lat, lon = points()
        values = 1000 + lat * 3 + np.mod(lon, 360)
        rng = np.random.default_rng(3)
        order = rng.permutation(lat.size)
        grid = m.canonical(lat[order], lon[order], values[order])
        self.assertEqual(grid.shape, m.SHAPE)
        self.assertAlmostEqual(grid[0, 0], 1000 + 270)
        self.assertAlmostEqual(grid[-1, 2], 1000 + 45 + 3)
        lat0, lon0 = points(0, 358.5)
        grid0 = m.canonical(lat0, lon0, 1000 + lat0 * 3 + lon0)
        np.testing.assert_allclose(grid, grid0)

    def test_broken_grids_are_rejected(self):
        lat, lon = points()
        values = lat.copy()
        with self.assertRaisesRegex(ValueError, "unvollständig"):
            m.canonical(lat[:-300], lon[:-300], values[:-300])
        bad = values.copy()
        bad[np.flatnonzero(lon == 180)[0]] += 5          # Naht −180/180 widersprüchlich
        with self.assertRaisesRegex(ValueError, "Doppelte"):
            m.canonical(lat, lon, bad)
        with self.assertRaisesRegex(ValueError, "1,5°"):
            m.canonical(lat, lon + 0.5, values)


class ClimatologyTests(unittest.TestCase):
    def test_harmonic_fit_recovers_climate_and_resumes(self):
        coef_t, coef_z = truth_coef()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "climatology"

            class FakeClient:
                calls = []

                def retrieve(self, dataset, request, target):
                    self.calls.append(int(request["year"][0]))
                    Path(target).write_text("x")

            client = FakeClient()
            original = m.read_era5
            m.read_era5 = lambda path, year: year_fields(year, coef_t, coef_z, noise=0.5)
            try:
                self.assertFalse(m.build_climatology(folder, budget_minutes=-1, client=client))
                self.assertEqual(len(client.calls), 1)               # Budget erschöpft nach erstem Jahr
                state = m.load_state(folder)
                self.assertEqual(list(state["years"]), [1991])
                self.assertTrue(m.build_climatology(folder, budget_minutes=500, client=client))
            finally:
                m.read_era5 = original
            self.assertEqual(sorted(client.calls), list(m.REF_YEARS))
            self.assertFalse((folder / m.STATE_FILE).exists())
            meta = json.loads((folder / "climatology.json").read_text())
            self.assertTrue(meta["complete"])
            self.assertLess(meta["max_monthly_deviation_k"], 0.5)
            fit_t, fit_z = m.load_climatology(folder)
            np.testing.assert_allclose(fit_t, coef_t, atol=0.05)
            np.testing.assert_allclose(fit_z, coef_z, atol=2.0)
            jan15 = m.climate_fields(fit_t, date(2027, 1, 15))
            self.assertEqual(jan15.shape, m.SHAPE)
            self.assertTrue(m.build_climatology(folder, client=None))      # fertig: kein Abruf

    def test_years_must_be_complete_unique_and_plausible(self):
        coef_t, coef_z = truth_coef()
        state = m.empty_state()
        days, t, z = year_fields(1999, coef_t, coef_z)
        with self.assertRaisesRegex(ValueError, "unvollständig"):
            m.accumulate_year(state, 1999, days[:-1], t[:-1], z[:-1])
        m.accumulate_year(state, 1999, days, t, z)
        with self.assertRaisesRegex(ValueError, "bereits"):
            m.accumulate_year(state, 1999, days, t, z)
        with self.assertRaisesRegex(ValueError, "Temperatur"):
            m.accumulate_year(state, 2000, *year_fields(2000, coef_t * 0 + 400, coef_z))
        with self.assertRaisesRegex(ValueError, "unvollständig"):
            m.finalize(state)

    def test_era5_request_matches_forecast_grid(self):
        r = m.era5_request(1995)
        self.assertEqual((r["time"], r["pressure_level"], r["grid"]), (["00:00"], ["10"], [1.5, 1.5]))
        self.assertEqual(r["variable"], ["temperature", "geopotential"])
        self.assertEqual(r["area"], [90, -180, 15, 180])


class ForecastTests(unittest.TestCase):
    def records(self, drop=None, dup=False, value_t=210.0):
        for var in ("t", "gh"):
            for step in m.STEPS:
                for member in range(m.MEMBERS):
                    if drop == (var, step, member):
                        continue
                    base = value_t if var == "t" else 30500.0
                    field = np.full(m.SHAPE, base + member * (0.01 if var == "t" else 1))
                    yield var, step, member, field
                    if dup and member == 5 and step == 0:
                        yield var, step, member, field

    def test_ensemble_mean_needs_all_101_members(self):
        t, z = m.ensemble_means(self.records())
        self.assertEqual(t.shape, (47,) + m.SHAPE)
        self.assertAlmostEqual(float(t[10, 0, 0]), 210 + 0.5)
        self.assertAlmostEqual(float(z[46, 5, 5]), 30500 + 50)
        with self.assertRaisesRegex(ValueError, "100 von 101"):
            m.ensemble_means(self.records(drop=("gh", 240, 17)))
        with self.assertRaisesRegex(ValueError, "doppelt"):
            m.ensemble_means(self.records(dup=True))
        with self.assertRaisesRegex(ValueError, "Temperatur"):
            m.ensemble_means(self.records(value_t=320.0))

    @unittest.skipUnless(__import__("importlib").util.find_spec("eccodes"), "eccodes fehlt")
    def test_grib_decoding_maps_members_and_grid(self):
        import eccodes
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.grib"
            with path.open("wb") as out:
                for number, step, short in ((7, 0, "t"), (7, 24, "gh")):
                    gid = eccodes.codes_grib_new_from_samples("regular_ll_pl_grib2")
                    for key, value in (("productDefinitionTemplateNumber", 1), ("shortName", short),
                                       ("typeOfLevel", "isobaricInhPa"), ("level", 10),
                                       ("dataDate", 20261215), ("dataTime", 0), ("stepUnits", 1),
                                       ("forecastTime", step), ("perturbationNumber", number),
                                       ("numberOfForecastsInEnsemble", 101), ("Ni", 240), ("Nj", 51),
                                       ("latitudeOfFirstGridPointInDegrees", 90.0),
                                       ("longitudeOfFirstGridPointInDegrees", 0.0),
                                       ("latitudeOfLastGridPointInDegrees", 15.0),
                                       ("longitudeOfLastGridPointInDegrees", 358.5),
                                       ("iDirectionIncrementInDegrees", 1.5), ("jDirectionIncrementInDegrees", 1.5)):
                        eccodes.codes_set(gid, key, value)
                    lat2, lon2 = np.meshgrid(m.LATS, m.LONS, indexing="ij")
                    base = 210.0 if short == "t" else 30500.0
                    eccodes.codes_set_values(gid, (base + lat2 / 10 + lon2 / 100).ravel())
                    eccodes.codes_write(gid, out)
                    eccodes.codes_release(gid)
            recs = list(m.grib_records(path, CYCLE, True))
            self.assertEqual([(r[0], r[1], r[2]) for r in recs], [("t", 0, 7), ("gh", 24, 7)])
            self.assertEqual(recs[0][3].shape, m.SHAPE)
            self.assertAlmostEqual(recs[0][3][0, 2], 210 + 9 + 0.03, places=2)
            with self.assertRaisesRegex(ValueError, "falschem Lauf"):
                list(m.grib_records(path, CYCLE + timedelta(days=1), True))
            self.assertEqual([r[2] for r in m.grib_records(path, CYCLE, False)], [0, 0])

    def test_s2s_request(self):
        r = m.s2s_request(CYCLE, True, "temperature")
        self.assertEqual((r["level_value"], r["forecast_type"], r["area"]), (["10_hpa"], "perturbed_forecast", [90, -180, 15, 180]))
        self.assertEqual(r["leadtime_hour"][0], "0")
        self.assertEqual(r["leadtime_hour"][-1], "1104")
        self.assertEqual(m.s2s_request(CYCLE, False, "geopotential_height")["forecast_type"], "control_forecast")

    def test_candidate_cycles_respect_release_delay(self):
        now = datetime(2026, 12, 17, 6, 0, tzinfo=timezone.utc)
        self.assertEqual([c.date() for c in m.candidate_cycles(now)],
                         [date(2026, 12, 15), date(2026, 12, 14), date(2026, 12, 13)])

    def test_u60_from_matching_archive_run_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "runs"; runs.mkdir()
            members = {f"p{i:03d}": [10.0 + i * 0.0] * 47 for i in range(1, 101)}
            members["c00"] = [10.0] * 47
            doc = {"cycle_utc": "2026-12-15T00:00:00Z", "forecast_step_hours": m.STEPS, "members": members}
            (runs / "20261215.json").write_text(json.dumps(doc))
            self.assertEqual(m.u60_means(Path(tmp), CYCLE), [10.0] * 47)
            self.assertIsNone(m.u60_means(Path(tmp), CYCLE + timedelta(days=1)))
            self.assertIsNone(m.u60_means(None, CYCLE))

    def test_publish_keeps_two_newest_runs_and_writes_facts(self):
        coef_t, _ = truth_coef()
        coef_t[1:] = 0
        coef_t[0] = 205.0
        t = np.full((47,) + m.SHAPE, 205.0)
        t[:, m.LATS >= 60, :] += 6.0
        z = np.full((47,) + m.SHAPE, 31000.0)
        z[:, 10, 40] = 29000.0
        z[:, 20, 120] = 32400.0
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for k in range(3):
                run = m.publish_run(root, CYCLE + timedelta(days=k), t, z, coef_t, u60=[12.5] * 47,
                                    render_maps=False)
            index = json.loads((root / "maps" / "index.json").read_text())
            self.assertEqual([r["cycle_utc"][:10] for r in index["runs"]], ["2026-12-17", "2026-12-16"])
            self.assertFalse((root / "maps" / "20261215").exists())
            day = run["days"][30]
            self.assertEqual((day["day"], day["valid"], day["image"]), (30, "2027-01-16", "t10_anom_d30.png"))
            self.assertAlmostEqual(day["polar_cap_anomaly_k"], 6.0)
            self.assertEqual(day["vortex_low"], {"dam": 2900.0, "lat": float(m.LATS[10]), "lon": 60.0})
            self.assertEqual(day["high"]["dam"], 3240.0)
            self.assertEqual(day["u60_mean_ms"], 12.5)
            self.assertEqual(len(run["days"]), 47)

    def test_forecast_waits_for_climatology_and_skips_published_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(m.main(["--root", tmp, "--forecast"]), 0)       # ohne Klimatologie: nichts
            self.assertFalse((root / "maps").exists())
            folder = root / "climatology"; folder.mkdir()
            k = 1 + 2 * m.HARMONICS
            np.savez_compressed(folder / m.CLIM_FILE, coef_t=np.zeros((k, P), np.float32),
                                coef_z=np.zeros((k, P), np.float32), lats=m.LATS, lons=m.LONS,
                                harmonics=np.array(m.HARMONICS))
            (root / "maps").mkdir()
            (root / "maps" / "index.json").write_text(json.dumps({"runs": [{"cycle_utc": "2026-12-15T00:00:00Z"}]}))
            now = datetime(2026, 12, 17, 6, tzinfo=timezone.utc)
            self.assertIsNone(m.build_forecast(root, now=now, client=object()))

    @unittest.skipUnless(all(__import__("importlib").util.find_spec(n) for n in ("cartopy", "matplotlib", "PIL")),
                         "Kartenpakete fehlen")
    def test_render_writes_png(self):
        anomaly = np.zeros(m.SHAPE); anomaly[5:15, 30:60] = 14
        height = np.full(m.SHAPE, 3050.0); height[12, 40] = 2900
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "x.png"
            m.render(dest, anomaly, height, cycle=CYCLE, step=720, valid=date(2027, 1, 14), u60=8.0, cap=3.2,
                     low={"dam": 2900, "lat": 72.0, "lon": 60.0}, high={"dam": 3200, "lat": 55.0, "lon": 180.0})
            from PIL import Image
            with Image.open(dest) as img:
                self.assertEqual(img.mode, "P")
                self.assertGreater(img.size[0], 800)
            self.assertLess(dest.stat().st_size, 400_000)


if __name__ == "__main__":
    unittest.main()
