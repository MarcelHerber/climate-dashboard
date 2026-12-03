"""Real Germany-only MOSMIX map slices, no synthetic grid interpolation."""
import importlib.util
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location("mosmix_chunks",ROOT/"scripts/build_mosmix_chunks.py")
mod=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)
AUDIT_SPEC=importlib.util.spec_from_file_location("mosmix_audit",ROOT/"scripts/audit_mosmix_release.py")
auditmod=importlib.util.module_from_spec(AUDIT_SPEC)
AUDIT_SPEC.loader.exec_module(auditmod)


class MOSMIXChunkTests(unittest.TestCase):
    def test_original_values_missing_data_cloud_layers_and_daily_sun(self):
        start=datetime(2026,10,27,0,tzinfo=timezone.utc)
        ts=[(start+timedelta(hours=i)).isoformat().replace("+00:00","Z") for i in range(48)]
        def station(i):
            return {
                "key":f"k{i}","id":str(i),"name":f"S{i}",
                "lat":50+i*.0001,"lon":8.6,"elev_m":110,
                "values":[12.0]*48,
                "sun1":([None]+[30.0]*47 if i==0 else [30.0]*48),
                "tx12":{"18":19.0,"42":21.0},
                "tn12":{"6":5.0,"30":7.0},
                "tx_all12":{"18":19.0,"42":21.0},
                "tn_all12":{"18":5.0,"42":7.0},
                "map_extra":{"RR1c":[2.0]*48,"RR3c":[8.0]*48,
                             "RR6c":[12.0]*48,"RRhc":[14.0]*48,
                             "RRdc":[16.0]*48,"FX1":[42.0]*48,
                             "FX3":[56.0]*48,"FXh":[70.0]*48,
                             "N":[90.0]*48,"Neff":[85.0]*48,
                             "Nl":[75.0]*48,"Nm":[40.0]*48,"Nh":[25.0]*48,
                             "VV":[0.8]*48,"VV10":[65.0]*48,"wwM":[85.0]*48,
                             "wwM6":[92.0]*48,"RRS1c":[1.5]*48,
                             "RRS3c":[4.5]*48,"wwS":[90.0]*48,
                             "wwT":[12.0]*48,"wwT6":[19.0]*48,
                             "wwC":[15.0]*48,"ww":[73]*48}}
        payload={"product":"DWD MOSMIX-L","issue_time":"2026-10-26T21:00:00Z",
                 "generated_at":"2026-10-26T21:05:00Z","timesteps":ts,
                 "station_count":150,"stations":[station(i) for i in range(150)]}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);input=root/"mosmix_ttt.json";dest=root/"out"
            input.write_text(json.dumps(payload),encoding="utf-8")
            meta=mod.build(input,dest)
            self.assertEqual(meta["schema"],2)
            self.assertEqual(len(meta["stations"]),150)
            self.assertNotIn("values",meta["stations"][0])
            self.assertEqual(len(meta["modes"]["hourly"]),48)
            self.assertEqual(len(meta["modes"]["tmax"]),2)
            self.assertEqual(len(meta["modes"]["sun"]),2)
            self.assertEqual(len(meta["modes"]["rainDay"]),2)
            self.assertEqual(len(meta["modes"]["gustDay"]),2)
            for mode in ("rain1","rain3","rain6","rain12","rain24",
                         "gust1","gust3","gust12","cloudN","cloudNeff",
                         "cloudNl","cloudNm","cloudNh",
                         "visibility","lowVis","fog1","fog6",
                         "snow1","snow3","snowProb",
                         "thunder1","thunder6","conv1","weatherCode"):
                self.assertEqual(len(meta["modes"][mode]),48,mode)
            def val(mode,index,station_index=1):
                frame=meta["modes"][mode][index]
                file=json.loads((dest/frame["path"]).read_text(encoding="utf-8"))
                self.assertEqual(file["issue_time"],meta["issue_time"])
                return file["values"][frame["slot"]][station_index]
            self.assertEqual(val("hourly",0),12.0)
            self.assertEqual(val("rain1",0),2.0)
            self.assertEqual(val("rain3",0),8.0)
            self.assertEqual(val("gust12",0),70.0)
            self.assertEqual(val("cloudNl",0),75.0)
            self.assertEqual(val("tmax",0),19.0)
            self.assertEqual(val("climateRange",0),14.0)
            self.assertEqual(len(meta["modes"]["climateRange"]),1)
            self.assertEqual(val("sun",0),12.0)
            self.assertEqual(val("rainDay",0),48.0)
            self.assertEqual(val("gustDay",0),42.0)
            self.assertEqual(val("visibility",0),0.8)
            self.assertEqual(val("fog1",0),85.0)
            self.assertEqual(val("snow1",0),1.5)
            self.assertEqual(val("thunder1",0),12.0)
            self.assertEqual(val("weatherCode",0),73)
            self.assertIsNone(val("sun",0,0))
            self.assertEqual(json.loads((dest/"manifest.json").read_text())["schema"],2)
            checked=auditmod.audit(dest,input)
            self.assertGreater(len(checked),10)
            # A wrong model run must never pass the release gate.
            f=dest/"maps"/"rain1"/"2026-10-27.json"
            tampered=json.loads(f.read_text(encoding="utf-8"))
            tampered["issue_time"]="2026-10-25T00:00:00Z"
            f.write_text(json.dumps(tampered),encoding="utf-8")
            with self.assertRaises(AssertionError):
                auditmod.audit(dest,input)

    def test_daylight_saving_day_lengths(self):
        z=timezone.utc
        def hours(start,count):
            return [(start+timedelta(hours=i)).isoformat().replace("+00:00","Z")
                    for i in range(count)]
        spring=hours(datetime(2026,3,29,0,tzinfo=z),23)
        fall=hours(datetime(2026,10,24,23,tzinfo=z),25)
        self.assertEqual(len(list(mod.local_sun_days(spring))[0][1]),23)
        self.assertEqual(len(list(mod.local_sun_days(fall))[0][1]),25)
        broken=fall[:4]+fall[5:]
        self.assertEqual(list(mod.local_sun_days(broken)),[])


class ClimateRangeTest(unittest.TestCase):
    def setUp(self):
        self.steps=[(datetime(2026,12,4,tzinfo=timezone.utc)+timedelta(hours=h)).isoformat() for h in range(25)]
        self.indices=list(range(25))
    def test_original_extrema(self):
        s={"tx_all12":{"12":4,"24":11},"tn_all12":{"12":-3,"24":0},"values":[99]*25}
        self.assertEqual(mod.climate_day_extrema(s,self.indices),(-3,11,"TX/TN"))
    def test_hybrid_preserves_midday_extrema(self):
        s={"tx_all12":{"18":7,"6":50},"tn_all12":{"18":-2,"6":-50},"values":[2]*25}
        s["values"][22]=-4
        self.assertEqual(mod.climate_day_extrema(s,self.indices),(-4,7,"TX/TN+TTT"))
        s["values"][22]=None
        self.assertIsNone(mod.climate_day_extrema(s,self.indices))
    def test_no_hourly_only(self):
        self.assertIsNone(mod.climate_day_extrema({"values":[1]*25},self.indices))
    def test_issue_time(self):
        self.assertEqual(list(mod.climate_day_indices(self.steps,self.steps[0])),[("2026-12-04",self.indices)])
        self.assertEqual(list(mod.climate_day_indices(self.steps,self.steps[1])),[])

if __name__=="__main__":
    unittest.main()
