"""Offline-Prüfungen für den Übergang von TEMP zu IGRA."""
import json
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_radiosonde_climatology as rs


class Radiosonde(unittest.TestCase):
    def setUp(self):
        # Simulierte Verbindungsfehler sollen keine Warnungen in GitHub Actions erzeugen.
        self.enterContext(patch.object(rs, "print", create=True))

    def test_calendar(self):
        self.assertEqual(rs.nominal(2026, 12, 31, 23), (date(2027, 1, 1), 0, 1))
        self.assertEqual(rs.temp_date(date(2027, 1, 1), 31), date(2026, 12, 31))
        self.assertEqual(rs.temp_date(date(2026, 12, 31), 1), date(2027, 1, 1))
        self.assertIsNone(rs.temp_date(date(2026, 2, 28), 31))
        self.assertEqual(rs.doy_index(date(2024, 2, 29)), 59)
        self.assertEqual(rs.doy_index(date(2026, 3, 1)), 60)

    def test_replacement_by_station_date_and_hour(self):
        today = datetime.now(timezone.utc).date()
        start = today - timedelta(days=2)
        gap = (today - timedelta(days=1)).isoformat() + "T12"
        old = (today - timedelta(days=61)).isoformat() + "T00"
        midnight, noon = [today.isoformat() + h for h in ("T00", "T12")]
        rec = {"start": start.isoformat(), "values": {"pw": {"00": [1, None, 0], "12": [2, None, None]}}}
        recent = {"stations": {"10393": rec}}
        data = {"stations": {"10393": {k: {"pw": 7} for k in (old, gap, midnight, noon)},
                             "10410": {midnight: {"pw": 2}}}}
        listing = f'href="gda01-temp-{today:%Y%m%d}1245.txt"'.encode()
        profile = (f"TTAA {today:%d}121 10393 99005 08012 20005 00100 08015 21005 "
                   "92550 03012 22510 85500 01120 23012 70990 09122 24016 "
                   "50545 25150 25020 40705 35560 25021 88999=").encode()
        with TemporaryDirectory() as tmp, patch.object(rs, "OUT", Path(tmp)):
            path = Path(tmp) / rs.DWD_FILE
            path.write_text(json.dumps(data))
            with patch.object(rs, "fetch", side_effect=[listing, profile]):
                rs.update_dwd(rs.igra_terms(recent))
            stations = json.loads(path.read_text())["stations"]
            self.assertEqual(set(stations["10393"]), {gap, noon})
            self.assertIn(midnight, stations["10410"])
            self.assertEqual(stations["10393"][noon]["t850"], -1.1)
            self.assertGreater(stations["10393"][noon]["pw"], 0)
            rec["values"]["pw"]["12"][-1] = 9
            with patch.object(rs, "fetch", side_effect=[listing, profile]):
                rs.update_dwd(rs.igra_terms(recent))
            self.assertEqual(set(json.loads(path.read_text())["stations"]["10393"]), {gap})

    def test_profiles_keep_newest_and_prefer_igra(self):
        times = [f"2026-12-{day:02d}T12" for day in range(10, 18)]
        rows = {t: {"lev": {}, "vals": {"t850": 0}} for t in reversed(times)}
        with TemporaryDirectory() as tmp, patch.object(rs, "OUT", Path(tmp)):
            self.assertTrue(rs.merge_profiles({"10393": rows}, "DWD"))
            replacement = {"10393": {times[-2]: {"lev": {}, "vals": {"t850": 1}}}}
            self.assertTrue(rs.merge_profiles(replacement, "IGRA"))
            self.assertFalse(rs.merge_profiles({"10393": rows}, "DWD"))
            records = json.loads((Path(tmp) / rs.PROFILE_FILE).read_text())["stations"]["10393"]
            self.assertEqual([r["time"] for r in records], times[::-1][:6])
            self.assertEqual(records[1]["source"], "IGRA")
            self.assertEqual(records[1]["vals"]["t850"], 1)

    def test_dwd_intermediate_hours_and_failed_file(self):
        today = datetime.now(timezone.utc).date()
        listing = "".join(f'href="gda01-temp-{today:%Y%m%d}{h:02d}45.txt"' for h in (0, 6, 12, 18, 19))
        def get(url, **opts):
            if url == rs.DWD_TXT:
                return listing.encode()
            hour = url[-8:-6]
            if hour == "19":
                raise RuntimeError("Testabbruch einer einzelnen Datei")
            return (f"TTAA {today:%d}{hour}1 10393 99005 08012 20005 00100 08015 21005 "
                    "92550 03012 22510 85500 01120 23012 70990 09122 24016 "
                    "50545 25150 25020 40705 35560 25021 88999=").encode()
        with TemporaryDirectory() as tmp, patch.object(rs, "OUT", Path(tmp)), patch.object(rs, "fetch", side_effect=get):
            rs.update_dwd({})
            profiles = json.loads((Path(tmp) / rs.PROFILE_FILE).read_text())["stations"]["10393"]
            self.assertEqual([r["time"][-2:] for r in profiles], ["18", "12", "06", "00"])
            self.assertEqual(profiles[0]["lev"]["t"][0], 8.0)
            self.assertEqual(profiles[0]["lev"]["td"][0], 6.8)
            current = json.loads((Path(tmp) / rs.DWD_FILE).read_text())["stations"]["10393"]
            self.assertEqual({t[-2:] for t in current}, {"00", "12"})

    def test_igra_profile_units(self):
        levels = []
        for i in range(6):
            row = [-99999] * 18
            row[:4] = [100000 - i * 5000, 100 + 450 * i, -99999, 2812 - 30 * i]
            row[9], row[14], row[16] = (6112 if i == 0 else -99999), 100, 0
            levels.append(row)
        profile = rs.igra_profile(list(reversed(levels)))
        self.assertEqual(profile["p"][0], 1000)
        self.assertEqual(profile["td"][0], 0)
        self.assertIsNone(profile["td"][1])
        self.assertEqual((profile["wd"][0], profile["ws"][0]), (270, 10.0))
        self.assertEqual(profile["z"][0], 100)

    def test_no_large_download_without_change(self):
        with TemporaryDirectory() as tmp, patch.object(rs, "OUT", Path(tmp)):
            root = Path(tmp)
            (root / "index.json").write_text(json.dumps({"stations": [{"wmo": "10393", "igra_modified": "same"}]}))
            (root / "aktuell.json").write_text('{"stations":{"10393":{}}}')
            (root / "klima_10393.json").write_text("{}")
            for listing in ({"GMM00010393-drvd.txt.zip": "same"}, {}):
                with patch.object(rs, "fetch_listing", return_value=listing), patch.object(rs, "read_station") as read, \
                     patch.object(sys, "argv", ["rs", "--stationen", "10393", "--ohne-dwd"]):
                    self.assertEqual(rs.main(), 0)
                    read.assert_not_called()


if __name__ == "__main__":
    unittest.main()
