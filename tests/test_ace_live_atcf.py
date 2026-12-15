import unittest
from datetime import datetime
import io
from datetime import timezone
from unittest.mock import patch
from scripts import ace_live_atcf
from scripts.ace_live_atcf import parse_deck, supplemental_rows, dedup, latest_ace_time, load_observations, untyped_summary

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
    def test_untyped_fixes_are_reported_but_never_counted(self):
        # IBTrACS, Dec 2026: provisional JTWC fixes carry NATURE "NR" (storm type not yet reported).
        def row(basin,stamp,nature,wind): return {"SID":basin+stamp[:10],"ISO_TIME":stamp,"BASIN":basin,"NATURE":nature,"USA_WIND":str(wind)}
        rows=[row("WP","2026-11-20 06:00:00","NR",100),row("WP","2026-11-20 09:00:00","NR",100),
              row("WP","2026-11-21 00:00:00","NR",30),row("NI","2026-12-11 00:00:00","NR",60),
              row("SI","2026-11-24 00:00:00","TS",50),row("SP","2025-03-01 00:00:00","NR",40),
              row("WP","2024-08-01 00:00:00","NR",80)]
        summary=untyped_summary(rows,now=datetime(2026,12,15,tzinfo=timezone.utc))
        self.assertEqual(summary["2026"]["WP"],{"observations":1,"ace":1.0,"last_time":"2026-11-20T06:00:00"})
        self.assertEqual(summary["2026"]["NI"]["ace"],0.4)
        self.assertEqual(summary["2026"]["GLOBAL"]["observations"],2)
        self.assertEqual(summary["2025"]["SP"]["observations"],1)    # Vorjahr noch vorläufig
        self.assertNotIn("2024",summary)                              # ältere Jahre nicht
        self.assertNotIn("SI",summary["2026"])                        # typisierte Termine nicht
        self.assertEqual(latest_ace_time(rows),datetime(2026,11,24))  # NR zählt weiterhin nicht
    def test_loader_reports_untyped_fixes_without_changing_rows(self):
        year=datetime.now(timezone.utc).year
        csv_text=("SID,ISO_TIME,BASIN,NATURE,USA_WIND,LAT,LON\n,,,,kts,,\n"
                  f"A,{year}-01-02 06:00:00,WP,NR,100,15.0,135.0\nB,{year}-01-03 00:00:00,SI,TS,50,-15.0,100.0\n")
        class Response(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self,*a): return False
        with patch.object(ace_live_atcf,"urlopen",lambda *a,**k: Response(csv_text.encode())), \
             patch.object(ace_live_atcf,"supplemental_rows",lambda cutoff: ([],[])):
            rows,provenance=load_observations("https://example.invalid/a.csv","https://example.invalid/b.csv")
        self.assertEqual(sorted(r["NATURE"] for r in rows),["NR","TS"])
        self.assertEqual(provenance["untyped_observations"][str(year)]["WP"]["observations"],1)
        self.assertEqual(provenance["ibtracs_last_observation"],f"{year}-01-03T00:00:00")
    def test_duplicate_sources_and_renamed_storm(self):
        r=parse_deck(self.record,"bwp252026.dat",self.cutoff,self.now)[0]
        self.assertEqual(len(list(dedup([r,dict(r),{**r,"SID":"WP262026","LAT":"12.2"}]))),1)
    def test_no_new_data_is_not_fresh_data(self):
        rows,sources=supplemental_rows(self.cutoff,self.now,fetch=lambda url:"<html></html>")
        self.assertEqual((rows,sources),([],[]))
if __name__=="__main__":unittest.main()
