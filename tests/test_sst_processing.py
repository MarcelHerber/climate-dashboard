import unittest
from datetime import date

import numpy as np
import xarray as xr

from scripts.sst.config import Region
from scripts.sst.processing import process_mur_region, summarize_region_statistics, validate_scientific_fields


def make_normals() -> xr.Dataset:
    values = np.full((365, 2, 3), 20.0, dtype=float)
    return xr.Dataset(
        {"sst": (("time", "lat", "lon"), values)},
        coords={"time": np.arange(365), "lat": [50.0, 51.0], "lon": [-1.0, 0.0, 1.0]},
    )


def make_mur() -> xr.Dataset:
    sst = np.array([[[293.15, 294.15, np.nan], [295.15, 296.15, 297.15]]])
    ice = np.array([[[0.0, 0.15, 0.0], [0.14, np.nan, 0.0]]])
    return xr.Dataset(
        {
            "analysed_sst": (("time", "lat", "lon"), sst, {"units": "K"}),
            "sea_ice_fraction": (("time", "lat", "lon"), ice),
        },
        coords={"time": [0], "lat": [50.0, 51.0], "lon": [-1.0, 0.0, 1.0]},
    )


class SstProcessingTests(unittest.TestCase):
    def test_kelvin_to_celsius_and_anomaly(self):
        fields = process_mur_region(make_mur(), make_normals(), date(2025, 1, 1))
        self.assertAlmostEqual(float(fields.absolute_c.sel(lat=50.0, lon=-1.0)), 20.0, places=6)
        self.assertAlmostEqual(float(fields.anomaly_c.sel(lat=50.0, lon=-1.0)), 0.0, places=6)

    def test_ice_at_015_is_masked(self):
        fields = process_mur_region(make_mur(), make_normals(), date(2025, 1, 1))
        self.assertTrue(np.isnan(fields.absolute_c.sel(lat=50.0, lon=0.0)))
        self.assertFalse(bool(fields.valid_mask.sel(lat=50.0, lon=0.0)))

    def test_land_nan_remains_nan_after_regridding_and_final_mask(self):
        fields = process_mur_region(make_mur(), make_normals(), date(2025, 1, 1))
        self.assertTrue(np.isnan(fields.absolute_c.sel(lat=50.0, lon=1.0)))
        self.assertTrue(np.isnan(fields.anomaly_c.sel(lat=50.0, lon=1.0)))

    def test_region_statistics_are_visible_extent_only_and_area_weighted(self):
        fields = process_mur_region(make_mur(), make_normals(), date(2025, 1, 1))
        region = Region("test", "Test", -1.0, 50.0, 0.0, 51.0)
        stats = summarize_region_statistics(fields, region)

        w50 = np.cos(np.deg2rad(50.0))
        w51 = np.cos(np.deg2rad(51.0))
        expected_abs_mean = (20.0 * w50 + 22.0 * w51 + 23.0 * w51) / (w50 + 2 * w51)
        expected_anom_mean = (0.0 * w50 + 2.0 * w51 + 3.0 * w51) / (w50 + 2 * w51)

        self.assertAlmostEqual(stats["absolute"]["mean"], expected_abs_mean, places=6)
        self.assertAlmostEqual(stats["absolute"]["min"], 20.0, places=6)
        self.assertAlmostEqual(stats["absolute"]["max"], 23.0, places=6)
        self.assertAlmostEqual(stats["anomaly"]["mean"], expected_anom_mean, places=6)
        self.assertAlmostEqual(stats["anomaly"]["min"], 0.0, places=6)
        self.assertAlmostEqual(stats["anomaly"]["max"], 3.0, places=6)

    def test_native_mur_grid_keeps_all_longitudes_in_anomaly(self):
        # Actual CoastWatch Europe extent: 7801 columns at 0.01 degrees.
        # Decimal float coordinates must survive modulo and xarray alignment.
        lon = np.arange(-3150, 4651, dtype=np.int64) / 100.
        lat = np.array([50.00, 50.01, 50.02])
        mur = xr.Dataset(
            {"analysed_sst": (("time", "lat", "lon"),
                              np.full((1, len(lat), len(lon)), 22.), {"units": "degree_C"}),
             "sea_ice_fraction": (("time", "lat", "lon"), np.zeros((1, len(lat), len(lon))))},
            coords={"time": [0], "lat": lat, "lon": lon})
        normals = xr.Dataset(
            {"sst": (("lat", "lon"), np.full((2, 2), 20.))},
            coords={"lat": [49., 51.], "lon": [-32., 47.]},
            attrs={"normal_month_day": "11-27", "reference_period": "1991-2020",
                   "reference_method": "daily_normal"})
        fields = process_mur_region(mur, normals, date(2026, 11, 27))
        self.assertEqual(fields.anomaly_c.shape, (3, 7801))
        np.testing.assert_array_equal(fields.anomaly_c.lon.values, lon)
        np.testing.assert_array_equal(fields.anomaly_c.lat.values, lat)
        np.testing.assert_allclose(fields.anomaly_c.values, 2.)

    def test_validation_accepts_plausible_fields(self):
        fields = process_mur_region(make_mur(), make_normals(), date(2025, 1, 1))
        validate_scientific_fields(fields)

    def test_implausible_absolute_sst_is_rejected(self):
        mur = make_mur()
        mur["analysed_sst"].loc[dict(lat=51.0, lon=1.0)] = 320.0
        fields = process_mur_region(mur, make_normals(), date(2025, 1, 1))
        with self.assertRaisesRegex(RuntimeError, "40"):
            validate_scientific_fields(fields)


if __name__ == "__main__":
    unittest.main()
