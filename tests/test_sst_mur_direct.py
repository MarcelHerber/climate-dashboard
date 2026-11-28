import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock
import numpy as np
import xarray as xr
from scripts.sst.config import Region
from scripts.sst.mur_direct import _granule_url, subset_mur_global, HOST, PREFIX

class MurDirectTest(unittest.TestCase):
    def test_only_exact_official_granule(self):
        day = date(2026, 11, 27)
        url = "https://" + HOST + PREFIX + "20261127090000-JPL-L4_GHRSST-SSTfnd-MUR-GLOB-v02.0-fv04.1.nc"
        session = Mock()
        session.get.return_value.json.return_value = {"feed":{"entry":[{"links":[{"href":"https://other.invalid/file.nc"},{"href":url}]}]}}
        self.assertEqual(_granule_url(day, session), url)
        with self.assertRaises(RuntimeError):
            _granule_url(date(2026,11,26), session)

    def test_native_subset(self):
        day = date(2026,11,27)
        lat = np.arange(4999,5003)/100.
        lon = np.arange(-101,-97)/100.
        ds = xr.Dataset({"analysed_sst":(("time","lat","lon"),np.full((1,4,4),285.),{"units":"K"}),
                         "sea_ice_fraction":(("time","lat","lon"),np.zeros((1,4,4)))},
                        coords={"time":[np.datetime64("2026-11-27T09:00:00")],"lat":lat,"lon":lon})
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp)/"source.nc", Path(tmp)/"out.nc"
            ds.to_netcdf(src,engine="netcdf4")
            subset_mur_global(day, Region("test","Test",-1.,50.,-.99,50.01),src,dst)
            with xr.open_dataset(dst) as out:
                self.assertEqual(out.analysed_sst.shape,(1,2,2))
                self.assertEqual(out.analysed_sst.attrs["units"],"K")
                np.testing.assert_array_equal(out.lon.values,[-1.,-.99])
