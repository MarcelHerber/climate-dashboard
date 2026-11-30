import unittest
from datetime import datetime
from scripts.ace_live_atcf import parse_deck, supplemental_rows, dedup, latest_ace_time

class TestOperationalACE(unittest.TestCase):
    def setUp(self):
        self.cutoff=datetime(2026,11,12)
        self.now=datetime(2026,11,30,18)
        self.record="WP, 25, 2026112906, , BEST, 0, 120N, 1300E, 65, 980, TY, 34, NEQ, 50, 50, 50, 50"
    def test_only_new_valid_synoptic_best_track(self):
        text="\n".join([self.record,self.record.replace("34, NEQ","50, NEQ"),
            self.record.replace("2026112906","2026111200"),
            self.record.replace("2026112906","2026112909"),
            self.record.replace("2026112906","2026120100"),
            self.record.replace("BEST","CARQ"),
            self.record.replace("TY,","EX,"),
            self.record.replace("65, 980","30, 980")])
        rows=parse_deck(text,"bwp252026.dat",self.cutoff,self.now)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["BASIN"],"WP")
        self.assertEqual(float(rows[0]["USA_WIND"])**2/10000,.4225)
        self.assertEqual(latest_ace_time(rows),datetime(2026,11,29,6))
    def test_southern_season_id_and_basin(self):
        row=self.record.replace("WP, 25","SH, 02").replace("120N, 1300E","120S, 1600E")
        rows=parse_deck(row,"bsh022027.dat",self.cutoff,self.now)
        self.assertEqual(rows[0]["BASIN"],"SP")
        self.assertEqual(float(rows[0]["LAT"]),-12)
    def test_duplicate_sources_and_renamed_storm(self):
        r=parse_deck(self.record,"bwp252026.dat",self.cutoff,self.now)[0]
        self.assertEqual(len(list(dedup([r,dict(r),{**r,"SID":"WP262026","LAT":"12.2"}]))),1)
    def test_no_new_data_is_not_fresh_data(self):
        rows,sources=supplemental_rows(self.cutoff,self.now,fetch=lambda url:"<html></html>")
        self.assertEqual((rows,sources),([],[]))
if __name__=="__main__":unittest.main()
