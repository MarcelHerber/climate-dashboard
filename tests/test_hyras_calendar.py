import sys
import unittest
from pathlib import Path

import numpy as np
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from hyras_calendar import closed_months, daily_status
import build_hyras_tmean_regions as tm
import build_hyras_tmin_regions as tn
import build_hyras_tmax_regions as tx


def series(start, stop):
    days = np.arange(np.datetime64(start), np.datetime64(stop))
    return xr.DataArray(np.ones((len(days), 2, 2)), dims=("time", "y", "x"),
                        coords={"time": days.astype("datetime64[ns]"), "x": [1,2], "y": [3,4]})


class CalendarTests(unittest.TestCase):
    def test_january(self):
        day = series("2027-01-01", "2027-01-02")
        self.assertEqual(daily_status(day, "time"), (2027, 0, "2027-01-01"))
        for module, name in [(tm,"tas"), (tx,"tasmax"), (tn,"tasmin")]:
            data = module.prepare_da(day.to_dataset(name=name))[0]
            self.assertEqual(data.shape, (1, 2, 2))
        self.assertEqual(daily_status(series("2027-01-01","2027-02-01"),"time")[1],1)

    def test_precipitation_includes_last_day_at_06_utc(self):
        from update_hyras_maps import date_sum
        rain = series("2026-12-01", "2027-01-02")
        rain["time"] = rain.time + np.timedelta64(6, "h")
        self.assertEqual(date_sum(rain, "2026-12-01", "2026-12-31")[0,0].item(), 31)

    def test_previous_year(self):
        year = series("2024-01-01", "2025-01-01")
        year[-1] = 32
        self.assertEqual(closed_months(year,"time",2024,"mean")[-1,0,0].item(),2)
        self.assertEqual(closed_months(year,"time",2024,"sum")[1,0,0].item(),29)
        for bad in (year[:-1], year[1:], year.isel(time=[0,0,1])):
            with self.assertRaises(ValueError):
                closed_months(bad,"time",2024,"sum")
