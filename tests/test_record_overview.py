import gzip
import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import build_record_overview as ro  # noqa: E402

NOW = "2026-12-17T08:00:00Z"
COLS = ro.COLUMNS


def write(path: Path, payload, gz=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    path.write_bytes(gzip.compress(raw) if gz else raw)


def days(year, last=None):
    d, out = date(year, 1, 1), []
    end = last or date(year, 12, 31)
    while d <= end:
        out.append(d.isoformat())
        d += timedelta(days=1)
    return out


class Fixture:
    """Kleines, vollständiges Abbild aller Quellen der Rekordübersicht."""

    def __init__(self, root: Path):
        self.root = root
        self.bl = root / "bl"
        self.gebietsmittel()
        self.kenntage(latest=2025)
        self.hyras()
        self.europe(current_year=2026)
        self.decades()
        self.annual()

    def gebietsmittel(self):
        rows = []
        for area in ("Deutschland", "Bayern", "Brandenburg/Berlin", "Thüringen/Sachsen-Anhalt"):
            for y in range(1990, 2027):
                for m in range(1, 13):
                    if y == 2026 and m == 12:
                        continue
                    temp = 8.0 + m * 0.5 + (y - 1990) * 0.01
                    rain = 60.0
                    if (y, m) == (2026, 6):
                        temp = 30.0          # wärmster Juni
                    if (y, m) == (2025, 12):
                        rain = 1.0           # trägt zum trockensten Winter 2025/26 bei
                    rows.append({"area": area, "date": f"{y}-{m:02d}", "temp": temp, "rain": rain,
                                 "sun": 150.0 if y >= 1995 else None})
        write(self.root / "data.json", rows)

    def kenntage(self, latest):
        years = {str(y): [10 + y % 3, 20] for y in range(1990, latest + 1)}
        if latest >= 2026:
            years["2026"] = [99, 1]
        write(self.root / "data" / "dwd_regional_annual_climate_days.json", {
            "version": 1, "areas": ["Deutschland", "Bayern"],
            "metrics": {"summer": {"label": "Sommertage", "years": years}}})

    def hyras(self):
        for p in ("tmax", "precipitation"):
            folder = self.bl / p
            for y in range(2000, 2027):
                ds = days(y, date(2026, 12, 15) if y == 2026 else None)
                vals = [10.0 + (i % 7) * 0.1 for i in range(len(ds))]
                if y == 2026:
                    vals[ds.index("2026-06-27")] = 40.0            # Rekord an allen Vergleichsarten
                    vals[ds.index("2026-02-02")] = -9.0 if p == "tmax" else 0.0
                write(folder / f"{y}.json", {"parameter": p, "year": y, "dates": ds,
                                             "regions": {"Deutschland": vals, "Bayern": vals,
                                                         "Thüringen/Sachsen-Anhalt": vals}})
            write(folder / "index.json", {"parameter": p})
        # Sonnenschein: nur das laufende Jahr → kein Vergleich möglich
        write(self.bl / "sunshine" / "2026.json", {"parameter": "sunshine", "year": 2026,
                                                   "dates": ["2026-01-01"], "regions": {"Deutschland": [5.0]}})

    def europe(self, current_year):
        def station(sid, name, start, tmax_record, prev, new=True, lowest=None):
            return {"id": f"DWD:{sid}", "source_id": sid, "name": name, "country_code": "DE",
                    "last_observation": "2026-12-15",
                    "tmax": {"record": tmax_record, "previous": prev, "new_absolute_current_year": new,
                             "start": start, "years": 2026 - int(start[:4]) + 1,
                             "lowest_record": lowest or {"value": -20.0, "date": "1985-01-08", "ties": 1}},
                    "tmin": {"record": {"value": -25.0, "date": "1985-01-08", "ties": 1}, "previous": None,
                             "new_absolute_current_year": False, "start": start,
                             "highest_record": {"value": 22.0, "date": "2026-08-05", "ties": 1}}}
        stations = [
            station("02600", "Kitzingen", "1947-01-01", {"value": 40.8, "date": "2026-06-26", "ties": 1},
                    {"value": 40.3, "date": "2015-07-05", "ties": 1}),
            station("20098", "Neu", "2020-01-01", {"value": 35.0, "date": "2026-06-26", "ties": 1},
                    {"value": 30.0, "date": "2022-07-01", "ties": 1}),
            {"id": "AT:1", "source_id": "1", "name": "Wien", "country_code": "AT", "tmax": {}, "tmin": {}},
        ]
        write(self.root / "europe_stations" / "index.json", {"current_year": current_year, "stations": stations})
        for i in range(366):
            d = date(2024, 1, 1) + timedelta(days=i)
            mmdd = d.strftime("%m-%d")
            tmax, tmin = [], []
            if mmdd == "06-26":
                tmax = [[0, 408, 20260626, 380, 19760626, 408, 20260626, 1, 28],
                        [1, 350, 20260626, 300, 20220626, 350, 20260626, 1, 50],
                        [2, 300, 20200626, 300, 20200626, 300, 20260626, 0, 0]]
            if mmdd == "01-04":   # Gleichstand mit 1940
                tmin = [[0, -182, 19400104, -182, 19400104, -182, 20260104, 0, 0]]
            if mmdd == "01-05":   # erster Wert für diesen Kalendertag: kein Rekord
                tmin = [[0, -150, 20260105, None, None, -150, 20260105, 0, None]]
            write(self.root / "europe_stations" / "calendar" / f"{mmdd}.json.gz",
                  {"payload_version": 1, "mmdd": mmdd, "current_year": current_year, "tmax": tmax, "tmin": tmin},
                  gz=True)

    def decades(self):
        stations = {"02600:19470101": {"id": "02600", "name": "Kitzingen", "state": "Bayern", "height": 188,
                                       "from": "1947-01-01"},
                    "00433:19380101": {"id": "00433", "name": "Berlin-Tempelhof", "state": "Berlin", "height": 48,
                                       "from": "1938-01-01"},
                    "20098:20200101": {"id": "20098", "name": "Neu", "state": "Bayern", "height": 300,
                                       "from": "2020-01-01"}}
        write(self.root / "data" / "dwd_decade_records.json", {
            "version": 2, "data_through": "2026-12-14", "data_start": "1781-01-01",
            "metrics": {"txk_high": {"label": "Höchstes Tmax", "unit": "°C", "direction": "desc"}},
            "stations": stations,
            "leaders": {"txk_high": {
                "Bayern": {"month-06-d3": [[40.8, "2026-06-26", "02600:19470101", 1],
                                           [40.3, "2015-06-30", "02600:19470101", 0]],
                           "month-12-d2": [[20.0, "2026-12-14", "02600:19470101", 1],
                                           [19.0, "1989-12-15", "02600:19470101", 0]],
                           "month-07-d1": [[38.0, "2019-07-01", "02600:19470101", 0]]},
                "Thüringen/Sachsen-Anhalt": {"month-06-d3": [[40.8, "2026-06-26", "02600:19470101", 1]]}}},
            "station_records": {"txk_high": {"Deutschland": {"month-06-d3": {
                "02600": [40.8, "2026-06-26", "02600:19470101", 1],
                "00433": [35.0, "2019-06-30", "00433:19380101", 0],
                "20098": [36.0, "2026-06-26", "20098:20200101", 1]}}}}})
        write(self.root / "data" / "dwd_decade_precip_records.json", {
            "version": 1, "data_through": "2026-12-14", "metric": "rsk_high",
            "metric_meta": {"label": "Höchster Tagesniederschlag", "unit": "mm", "direction": "desc"},
            "stations": {}, "leaders": {"Deutschland": {"month-12-d2": [[169.0, "2026-12-14", "04607:19500101", 1],
                                                                        [129.3, "1982-12-16", "01395:19300101", 0]]}},
            "station_records": {"Deutschland": {}}})

    def annual(self):
        meta = {"txx": {"label": "TXx", "description": "Höchstes Tagesmaximum des Jahres", "unit": "°C",
                        "direction": "desc", "kind": "extreme"},
                "hot_days_max": {"label": "max. Hitzetage ≥30 °C", "unit": "Tage", "direction": "desc",
                                 "kind": "station_year_count"},
                "tnn": {"label": "TNn", "description": "Tiefstes Tagesminimum des Jahres", "unit": "°C",
                        "direction": "asc", "kind": "extreme"}}
        records = {"Bayern": {}}
        for y in range(1990, 2027):
            records["Bayern"][str(y)] = {"txx": [35.0 + (y % 5) * 0.5, f"{y}-07-01", "02600:19470101", 0],
                                         "hot_days_max": [20 + y % 10, "02600:19470101", 0],
                                         "tnn": [-20.0, f"{y}-01-10", "02600:19470101", 0]}
        records["Bayern"]["2026"] = {"txx": [40.8, "2026-06-26", "02600:19470101", 1],
                                     "hot_days_max": [29, "02600:19470101", 1],
                                     "tnn": [-15.0, "2026-01-04", "02600:19470101", 1]}
        write(self.root / "data" / "dwd_annual_extremes.json", {
            "data_through": "2026-12-15", "metrics": meta, "records": records,
            "stations": {"02600:19470101": {"id": "02600", "name": "Kitzingen", "state": "Bayern", "height": 188,
                                            "from": "1947-01-01"}}})


def run(root: Path, bl=True, now=NOW, years=(2026,)):
    argv = ["--root", str(root), "--now", now]
    if bl:
        argv += ["--bundeslaender-root", str(root / "bl")]
    for y in years:
        argv += ["--year", str(y)]
    ro.main(argv)
    return json.loads((root / "data" / "rekorduebersicht" / f"{years[-1]}.json").read_text(encoding="utf-8"))


def rows(doc, **match):
    out = [dict(zip(doc["columns"], r)) for r in doc["rows"]]
    return [r for r in out if all(r.get(k) == v for k, v in match.items())]


class RecordOverviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.fx = Fixture(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_gebietsmittel_months_seasons_ytd_and_ranks(self):
        doc = run(self.root)
        june = rows(doc, src="gm", where="Bayern", period="month:06", metric="gm_temp_high")
        self.assertEqual(len(june), 1)
        self.assertEqual((june[0]["value"], june[0]["rank"], june[0]["since"]), (30.0, 1, 1990))
        self.assertEqual(june[0]["prev_date"], "2025")
        winter = rows(doc, src="gm", where="Bayern", period="season:winter", metric="gm_rain_low")
        self.assertEqual(winter[0]["rank"], 1)          # Dezember 2025 zählt zum Winter 2025/26
        ytd = rows(doc, src="gm", where="Bayern", period="ytd:11", metric="gm_temp_high")
        self.assertTrue(ytd and ytd[0]["flags"] & ro.RUNNING)
        self.assertFalse(rows(doc, src="gm", period="year"))  # Dezember fehlt: kein Jahreswert
        self.assertFalse(rows(doc, where="Thüringen/Sachsen-Anhalt"))
        self.assertEqual(doc["areas"]["Brandenburg/Berlin"], ["Berlin"])
        self.assertTrue(all(r["rank"] <= 3 for r in rows(doc, src="gm")))
        # Sonne erst ab 1995 → Vergleich seit 1995 (Winter erst ab 1995/96 vollständig)
        sun = [r for r in rows(doc, src="gm") if r["metric"].startswith("gm_sun")]
        self.assertEqual({r["since"] for r in sun if r["period"].startswith("month")}, {1995})
        self.assertEqual({r["since"] for r in sun if r["period"] == "season:winter"}, {1996})

    def test_kenntage_wait_for_dwd_annual_value_then_rank(self):
        doc = run(self.root)
        self.assertEqual(doc["sources"]["gmk"]["status"], "pending")
        self.assertIn("nach Jahresende", doc["sources"]["gmk"]["note"])
        self.fx.kenntage(latest=2026)
        doc = run(self.root)
        high = rows(doc, src="gmk", where="Deutschland", metric="gmk_summer_high")
        self.assertEqual((high[0]["value"], high[0]["rank"], high[0]["cat"]), (99, 1, "kenntage"))
        low = rows(doc, src="gmk", where="Bayern", metric="gmk_summer_low")
        self.assertEqual(low[0]["value"], 1)

    def test_hyras_follows_the_record_monitor(self):
        doc = run(self.root)
        hy = rows(doc, src="hy", where="Bayern", metric="hy_tmax_high")
        periods = {r["period"] for r in hy if r["date"] == "2026-06-27"}
        self.assertEqual(periods, {"day:06-27", "decade:06-3", "month:06", "season:summer", "year"})
        year = next(r for r in hy if r["period"] == "year")
        self.assertTrue(year["flags"] & ro.RUNNING and year["flags"] & ro.PRELIM)
        day = next(r for r in hy if r["period"] == "day:06-27")
        self.assertFalse(day["flags"] & ro.RUNNING)
        self.assertEqual(day["since"], 2000)
        self.assertTrue(rows(doc, src="hy", metric="hy_tmax_low", period="day:02-02"))
        self.assertFalse([r for r in rows(doc, src="hy") if r["metric"] == "hy_precipitation_low"])
        self.assertFalse(rows(doc, src="hy", where="Thüringen/Sachsen-Anhalt"))
        self.assertFalse([r for r in rows(doc, src="hy") if "sunshine" in r["metric"]])
        self.assertIn("Sonnenschein-Flächenmittel: Archiv mit nur 0 Vorjahren", doc["sources"]["hy"]["note"])

    def test_station_records_need_history_and_ten_years(self):
        doc = run(self.root)
        abs_rows = rows(doc, src="abs")
        self.assertEqual({(r["where"], r["metric"]) for r in abs_rows},
                         {("02600", "st_tx_high"), ("02600", "st_tn_high")})
        kit = next(r for r in abs_rows if r["metric"] == "st_tx_high")
        self.assertEqual((kit["value"], kit["prev"], kit["prev_date"]), (40.8, 40.3, "2015-07-05"))
        self.assertEqual(doc["stations"]["02600"][:2], ["Kitzingen", "Bayern"])
        self.assertEqual(doc["stations"]["02600"][3], 1947)
        cal = rows(doc, src="cal")
        self.assertEqual({(r["period"], r["metric"]) for r in cal},
                         {("day:06-26", "cal_tx_high"), ("day:01-04", "cal_tn_low")})
        tie = next(r for r in cal if r["period"] == "day:01-04")
        self.assertTrue(tie["flags"] & ro.TIE)
        self.assertNotIn("20098", {r["where"] for r in rows(doc, src="dek_st")})   # nur 7 Jahre

    def test_decades_for_states_and_stations(self):
        doc = run(self.root)
        land = rows(doc, src="dek_land", where="Bayern")
        self.assertEqual({r["period"] for r in land}, {"decade:06-3", "decade:12-2"})
        june = next(r for r in land if r["period"] == "decade:06-3")
        self.assertEqual((june["station"], june["prev"], june["prev_station"]), ("02600", 40.3, "02600"))
        self.assertFalse(june["flags"] & ro.RUNNING)
        dec = next(r for r in land if r["period"] == "decade:12-2")
        self.assertTrue(dec["flags"] & ro.RUNNING)
        precip = rows(doc, src="dek_land", metric="dek_rsk_high")
        self.assertEqual(precip[0]["where"], "Deutschland")
        st = rows(doc, src="dek_st")
        self.assertEqual([r["where"] for r in st], ["02600"])
        self.assertFalse(rows(doc, where="Thüringen/Sachsen-Anhalt"))

    def test_annual_extremes_and_station_kenntage(self):
        doc = run(self.root)
        txx = rows(doc, src="jx", metric="jx_txx")
        self.assertEqual((txx[0]["cat"], txx[0]["value"], txx[0]["date"], txx[0]["station"]),
                         ("jahr", 40.8, "2026-06-26", "02600"))
        self.assertEqual(doc["metrics"]["jx_txx"]["label"], "Höchstes Tagesmaximum (TXx)")
        hot = rows(doc, src="jx", metric="jx_hot_days_max")
        self.assertEqual((hot[0]["cat"], hot[0]["value"], hot[0]["prev"], hot[0]["date"]), ("kenntage", 29, 29, None))
        self.assertTrue(hot[0]["flags"] & ro.TIE and hot[0]["flags"] & ro.RUNNING)
        self.assertFalse(rows(doc, src="jx", metric="jx_tnn"))   # −15 °C ist kein Kälterekord

    def test_partial_hyras_failure_and_recovery(self):
        before = run(self.root)
        path = self.fx.bl / "tmax/2026.json"
        raw = path.read_bytes()
        path.unlink()
        for _ in range(2):
            after = run(self.root)
            self.assertEqual(after["sources"]["hy"]["status"], "carried")
            self.assertIn("tmax", after["sources"]["hy"]["note"])
            self.assertEqual(rows(before, src="hy"), rows(after, src="hy"))
        path.write_bytes(raw)
        recovered = run(self.root)
        self.assertEqual(recovered["sources"]["hy"]["status"], "ok")
        self.assertEqual(rows(before, src="hy"), rows(recovered, src="hy"))

    def test_failed_sources_keep_last_valid_state(self):
        first = run(self.root)
        self.assertGreater(len(rows(first, src="hy")), 0)
        self.fx.europe(current_year=2027)                        # Jahreswechsel bei den Stationen
        (self.root / "data" / "dwd_annual_extremes.json").unlink()
        second = run(self.root, bl=False, now="2026-12-18T08:00:00Z")
        for src in ("hy", "abs", "cal", "jx"):
            self.assertEqual(second["sources"][src]["status"], "carried", src)
            self.assertEqual(len(rows(second, src=src)), len(rows(first, src=src)), src)
            self.assertIn("Nicht aktualisiert", second["sources"][src]["note"])
        self.assertEqual(second["sources"]["gm"]["status"], "ok")
        self.assertIn("02600", second["stations"])
        self.assertTrue(second["notes"])

    def test_source_returning_nothing_keeps_previous_rows(self):
        first = run(self.root)
        records = json.loads((self.root / "data" / "dwd_decade_records.json").read_text())
        records["leaders"]["txk_high"] = {}
        records["station_records"]["txk_high"] = {"Deutschland": {}}
        (self.root / "data" / "dwd_decade_records.json").write_text(json.dumps(records))
        precip = json.loads((self.root / "data" / "dwd_decade_precip_records.json").read_text())
        precip["leaders"] = {}
        (self.root / "data" / "dwd_decade_precip_records.json").write_text(json.dumps(precip))
        second = run(self.root)
        self.assertEqual(second["sources"]["dek_land"]["status"], "carried")
        self.assertEqual(len(rows(second, src="dek_land")), len(rows(first, src="dek_land")))

    def test_index_and_year_rollover(self):
        self.assertEqual(ro.target_years(datetime(2027, 1, 5, tzinfo=timezone.utc), None), [2026, 2027])
        self.assertEqual(ro.target_years(datetime(2026, 6, 5, tzinfo=timezone.utc), None), [2026])
        run(self.root)
        index = json.loads((self.root / "data" / "rekorduebersicht" / "index.json").read_text())
        self.assertEqual(index["latest"], 2026)
        self.assertEqual(index["years"][0]["file"], "2026.json")
        self.assertEqual(index["years"][0]["status"]["gmk"], "pending")

    def test_output_is_valid_and_compact(self):
        doc = run(self.root)
        self.assertEqual(doc["columns"], COLS)
        for r in doc["rows"]:
            self.assertEqual(len(r), len(COLS))
            self.assertIn(r[1], ro.SOURCES)
            self.assertIn(r[3], doc["metrics"])
            if ro.SOURCES[r[1]]["level"] == "station":
                self.assertIn(r[2], doc["stations"])
        text = (self.root / "data" / "rekorduebersicht" / "2026.json").read_text(encoding="utf-8")
        self.assertNotIn("\n", text)
        self.assertIn("Höchstes Tmax", text)                   # UTF-8, nicht escaped


class StatusIntegrationTests(unittest.TestCase):
    def test_data_status_and_watchdog(self):
        import build_data_status as status
        import recover_live_data as watchdog
        today = date.today().isoformat()
        doc = {"generated_at": "x", "rows": [[1]] * 5, "sources": {
            "hy": {"status": "ok", "data_through": today}, "abs": {"status": "ok", "data_through": today},
            "cal": {"status": "ok", "data_through": today}, "gmk": {"status": "pending", "label": "Kenntage"}}}
        files = {"data/rekorduebersicht/index.json": {"latest": 2026}, "data/rekorduebersicht/2026.json": doc}
        items = []
        with patch.object(status, "read_json", lambda rel: files.get(rel)):
            status.add_record_overview(items)
        self.assertEqual((items[0]["id"], items[0]["status"]), ("record_overview", "current"))
        doc["sources"]["cal"] = {"status": "carried", "label": "Stationen · Kalendertagsrekorde",
                                 "data_through": "2026-01-01"}
        items = []
        with patch.object(status, "read_json", lambda rel: files.get(rel)):
            status.add_record_overview(items)
        self.assertEqual(items[0]["status"], "incomplete")
        self.assertIn("Kalendertagsrekorde", items[0]["note"])
        items = []
        with patch.object(status, "read_json", lambda rel: None):
            status.add_record_overview(items)
        self.assertEqual(items[0]["status"], "unknown")

        self.assertIn(("record_overview", "main/data/rekorduebersicht/index.json", "build-record-overview.yml", 720),
                      watchdog.SOURCES)
        now = datetime(2026, 12, 17, 12, tzinfo=timezone.utc)
        manifest = {"version": 1, "years": [{"year": 2026}], "generated_at": "2026-12-16T07:50:00Z"}
        self.assertTrue(watchdog.needs_recovery("record_overview", manifest, now))
        manifest["generated_at"] = "2026-12-17T07:50:00Z"
        self.assertFalse(watchdog.needs_recovery("record_overview", manifest, now))


if __name__ == "__main__":
    unittest.main()
