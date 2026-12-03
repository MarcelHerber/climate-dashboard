"""Regression tests for the fixed UTC climate-day approximation."""
import unittest
from datetime import datetime,timedelta,timezone
from build_mosmix_chunks import climate_day_extrema,climate_day_indices

class ClimateRangeTest(unittest.TestCase):
    def setUp(self):
        self.steps=[(datetime(2026,12,4,tzinfo=timezone.utc)+timedelta(hours=h)).isoformat() for h in range(25)]
        self.indices=list(range(25))
    def test_original_extrema(self):
        s={"tx_all12":{"12":4,"24":11},"tn_all12":{"12":-3,"24":0},"values":[99]*25}
        self.assertEqual(climate_day_extrema(s,self.indices),(-3,11,"TX/TN"))
    def test_hybrid_preserves_midday_extrema(self):
        s={"tx_all12":{"18":7,"6":50},"tn_all12":{"18":-2,"6":-50},"values":[2]*25}
        s["values"][22]=-4
        self.assertEqual(climate_day_extrema(s,self.indices),(-4,7,"TX/TN+TTT"))
        s["values"][22]=None
        self.assertIsNone(climate_day_extrema(s,self.indices))
    def test_no_hourly_only(self):
        self.assertIsNone(climate_day_extrema({"values":[1]*25},self.indices))
    def test_issue_time(self):
        self.assertEqual(list(climate_day_indices(self.steps,self.steps[0])),[("2026-12-04",self.indices)])
        self.assertEqual(list(climate_day_indices(self.steps,self.steps[1])),[])

if __name__=="__main__":
    unittest.main()
