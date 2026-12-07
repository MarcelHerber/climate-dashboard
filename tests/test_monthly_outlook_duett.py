"""Offline tests of DUETT hourly minutes -> valid daily regional sunshine hours."""
from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_monthly_outlook_duett as duett


class DuettTests(unittest.TestCase):
    def listing(self, dates):
        return "<html>" + "".join(
            f'<a href="SDU_duett_1km_DE_60min_{stamp}_008d.nc">SDU</a>'
            for day in dates for stamp in duett.hour_keys(day)
        ) + "</html>"

    def test_no_first_day_returns_empty_not_zero(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(duett, "get", return_value=b'<html></html>'):
            payload = duett.build(today=date(2026, 12, 2), previous=None, work=Path(tmp))
        self.assertEqual(payload['month'], '2026-12')
        self.assertEqual(payload['dates'], [])
        self.assertIsNone(payload['data_through'])
        self.assertTrue(all(r['daily']==[] and r['running']==[] for r in payload['regions'].values()))

    def test_index_requires_exact_1km_sdu_file_and_latest_revision(self):
        html = self.listing([date(2026, 11, 1)])
        html += '<a href="SDU_duett_1km_DE_60min_202611010050_009a.nc">NEW</a>'
        html += '<a href="SDU_duett_2km_DE_60min_202611010050_010a.nc">OLD</a>'
        listing = duett.source_index(html, "202611")
        self.assertEqual(len(listing), 24)
        self.assertTrue(listing["202611010050"].endswith("_009a.nc"))

    def test_partial_listing_keeps_verified_observations(self):
        previous = {"schema_version":1,"forecast":False,"month":"2026-11","data_through":"2026-11-03","dates":["2026-11-01","2026-11-02","2026-11-03"],"regions":{r:{"daily":[2,3,4]} for r in duett.REGIONS}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(duett,"get",return_value=self.listing([date(2026,11,1),date(2026,11,2)]).encode()):
            payload=duett.build(today=date(2026,11,4),previous=previous,work=Path(tmp))
        self.assertEqual(payload['data_through'],'2026-11-03')

    def test_incomplete_hour_blocks_day_not_zero(self):
        html = self.listing([date(2026, 11, 1), date(2026, 11, 3)])
        index = duett.source_index(html, "202611")
        self.assertEqual(duett.consecutive_days(index, date(2026, 11, 3)),
                         ["2026-11-01"])
        self.assertEqual(len(duett.hour_keys(date(2026, 11, 1))), 24)

    def test_coverage_rejects_missing_even_when_dark(self):
        masks = {"Deutschland": np.ones((2, 2), dtype=bool)}
        with self.assertRaises(ValueError):
            duett.area_hourly_minutes(np.array([[0, np.nan], [0, 0]]), masks)
        self.assertEqual(duett.area_hourly_minutes(np.zeros((2, 2)), masks),
                         {"Deutschland": 0.0})

    def test_previous_observations_must_be_contiguous(self):
        old = {
            "schema_version": 1, "forecast": False, "month": "2026-11",
            "data_through": "2026-11-03",
            "dates": ["2026-11-01", "2026-11-03"],
            "regions": {"Deutschland": {"daily": [2, 4]}},
        }
        with patch.object(duett, "REGIONS", ("Deutschland",)):
            with self.assertRaises(ValueError):
                duett.validate_previous(old, "2026-11")

    def test_24_sdu_hours_make_12h_day(self):
        with tempfile.TemporaryDirectory() as tmp:
            shapes = {"Deutschland": np.ones((2, 2), dtype=bool),
                      "Hessen": np.array([[True, False], [False, False]])}
            x = np.array([0, 1000], dtype=float)
            y = np.array([0, 1000], dtype=float)
            with patch.object(duett, "REGIONS", ("Deutschland", "Hessen")), \
                 patch.object(duett, "get", return_value=self.listing([date(2026, 11, 1)]).encode()), \
                 patch.object(duett, "load_sdu", return_value=(x, y, np.ones((2, 2))*30)), \
                 patch.object(duett, "build_masks", return_value=shapes), \
                 patch.object(duett, "load_states", return_value={}):
                payload = duett.build(today=date(2026, 11, 2), previous=None,
                                      work=Path(tmp), workers=2)
            self.assertEqual(payload["dates"], ["2026-11-01"])
            self.assertEqual(payload["regions"]["Deutschland"]["daily"], [12.0])
            self.assertEqual(payload["regions"]["Hessen"]["running"], [12.0])
            self.assertFalse(payload["forecast"])


OLD = "SDU_duett_1km_DE_60min_{stamp}_{revision}.nc"  # bis 2026-12-01 11:50 UTC
NEW = "SDU_duett_1km_DE_60min_{stamp}.nc"             # ab 2026-12-01 12:50 UTC
TEST_REGIONS = ("Deutschland", "Hessen")


def href(name: str) -> str:
    return f'<a href="{name}">{name}</a>'


def day_names(day: date, schema: str = NEW, revision: str = "008", skip: tuple[str, ...] = ()) -> list[str]:
    return [schema.format(stamp=stamp, revision=revision)
            for stamp in duett.hour_keys(day) if stamp[-4:-2] not in skip]


def switch_day_names() -> list[str]:
    """1 December 2026 as DWD published it: 00:50-11:50 with, 12:50-23:50 without revision."""
    return [OLD.format(stamp=s, revision="008") if int(s[8:10]) < 12 else NEW.format(stamp=s)
            for s in duett.hour_keys(date(2026, 12, 1))]


def page(names: list[str]) -> str:
    return "<html><pre>" + "".join(href(n) for n in names) + "</pre></html>"


def cached(month: str, days: int, value: float = 10.0) -> dict:
    start = date.fromisoformat(month + "-01")
    dates = [(start + timedelta(days=i)).isoformat() for i in range(days)]
    return {"schema_version": 1, "forecast": False, "month": month,
            "data_through": dates[-1] if dates else None, "dates": dates,
            "regions": {r: {"daily": [value] * days} for r in TEST_REGIONS}}


class DuettFilenameSchemaTests(unittest.TestCase):
    """DWD dropped the revision suffix of the hourly SDU files on 2026-12-01 at 12:50 UTC."""

    def run_build(self, today: date, previous: dict | None, listing: str):
        """build() offline: every hourly grid is 30 SDU minutes, i.e. 12.0 h per complete day."""
        calls: list[str] = []

        def fake_get(url, **_kwargs):
            calls.append(url)
            return listing.encode() if url == duett.BASE else b"netcdf"

        axis = np.array([0, 1000], dtype=float)
        masks = {"Deutschland": np.ones((2, 2), dtype=bool),
                 "Hessen": np.array([[True, False], [False, False]])}
        log = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(duett, "REGIONS", TEST_REGIONS), \
                patch.object(duett, "get", side_effect=fake_get), \
                patch.object(duett, "load_sdu", return_value=(axis, axis, np.full((2, 2), 30.0))), \
                patch.object(duett, "build_masks", return_value=masks), \
                patch.object(duett, "load_states", return_value={}), \
                redirect_stdout(log):
            payload = duett.build(today=today, previous=previous, work=Path(tmp), workers=2)
        downloaded = [url[len(duett.BASE):] for url in calls if url != duett.BASE]
        return payload, downloaded, log.getvalue()

    # --- Dateinamen ---------------------------------------------------------

    def test_new_schema_without_revision_is_recognised(self):
        index = duett.source_index(page(day_names(date(2026, 12, 2))), "202612")
        self.assertEqual(len(index), 24)
        self.assertEqual(index["202612020050"], "SDU_duett_1km_DE_60min_202612020050.nc")
        self.assertEqual(duett.consecutive_days(index, date(2026, 12, 2)), [])  # 1.12. fehlt
        self.assertEqual(index["202612022350"], "SDU_duett_1km_DE_60min_202612022350.nc")

    def test_old_schema_with_revision_still_recognised(self):
        index = duett.source_index(page(day_names(date(2026, 11, 30), OLD, "008d")), "202611")
        self.assertEqual(len(index), 24)
        self.assertEqual(index["202611300050"], "SDU_duett_1km_DE_60min_202611300050_008d.nc")

    def test_switch_day_with_both_schemas_is_one_complete_day(self):
        index = duett.source_index(page(switch_day_names()), "202612")
        self.assertEqual(duett.consecutive_days(index, date(2026, 12, 1)), ["2026-12-01"])
        self.assertEqual(index["202612011150"], "SDU_duett_1km_DE_60min_202612011150_008.nc")
        self.assertEqual(index["202612011250"], "SDU_duett_1km_DE_60min_202612011250.nc")

    def test_malformed_and_foreign_files_are_ignored(self):
        foreign = [
            "SDU_duett_1km_DE_60min_202612011250_.nc",     # leere Revision
            "SDU_duett_2km_DE_60min_202612011250.nc",      # 2-km-Produkt
            "SDU_duett_1km_DE_60min_20261201125.nc",       # 11-stelliger Zeitstempel
            "SDU_duett_1km_DE_60min_202612011250.nc.md5",  # Begleitdatei
            "SDU_duett_1km_DE_60min_202612011220.nc",      # keine synoptische HH:50-Stunde
            "SDU_duett_1km_DE_month_202611.nc",            # Monatsprodukt
            "SDU_duett_1km_DE_60min_202611301250.nc",      # anderer Monat
        ]
        self.assertEqual(duett.source_index(page(foreign), "202612"), {})

    # --- Revisionsauswahl ---------------------------------------------------

    def test_highest_explicit_revision_wins_regardless_of_order(self):
        names = ["SDU_duett_1km_DE_60min_202612011150_008.nc",
                 "SDU_duett_1km_DE_60min_202612011150_009a.nc",
                 "SDU_duett_1km_DE_60min_202612011150.nc"]
        for ordered in (names, names[::-1], [names[2], names[0], names[1]]):
            with self.subTest(order=ordered):
                index = duett.source_index(page(ordered), "202612")
                self.assertEqual(index, {"202612011150": "SDU_duett_1km_DE_60min_202612011150_009a.nc"})

    def test_explicit_revision_preferred_over_file_without_revision(self):
        names = ["SDU_duett_1km_DE_60min_202612011150.nc", "SDU_duett_1km_DE_60min_202612011150_008.nc"]
        for ordered in (names, names[::-1]):
            with self.subTest(order=ordered):
                index = duett.source_index(page(ordered), "202612")
                self.assertEqual(index["202612011150"], "SDU_duett_1km_DE_60min_202612011150_008.nc")

    def test_file_without_revision_used_when_it_is_the_only_one(self):
        index = duett.source_index(page(["SDU_duett_1km_DE_60min_202612011250.nc"]), "202612")
        self.assertEqual(index, {"202612011250": "SDU_duett_1km_DE_60min_202612011250.nc"})

    # --- Unvollständige Tage ------------------------------------------------

    def test_missing_switch_hour_blocks_the_whole_day(self):
        names = [n for n in switch_day_names() if "202612011250" not in n]
        index = duett.source_index(page(names), "202612")
        self.assertEqual(len(index), 23)
        self.assertEqual(duett.consecutive_days(index, date(2026, 12, 1)), [])

    def test_missing_hour_stops_the_contiguous_range_without_zero_filling(self):
        names = switch_day_names() + day_names(date(2026, 12, 2)) + day_names(date(2026, 12, 3), skip=("17",))
        names += day_names(date(2026, 12, 4))
        payload, downloaded, _ = self.run_build(date(2026, 12, 5), None, page(names))
        self.assertEqual(payload["dates"], ["2026-12-01", "2026-12-02"])
        self.assertEqual(payload["regions"]["Deutschland"]["daily"], [12.0, 12.0])
        self.assertEqual(len(downloaded), 48)
        self.assertFalse(any("20261203" in n or "20261204" in n for n in downloaded))

    def test_incomplete_first_day_publishes_no_observations(self):
        names = [n for n in switch_day_names() if "202612012350" not in n] + day_names(date(2026, 12, 2))
        payload, downloaded, log = self.run_build(date(2026, 12, 3), cached("2026-11", 30), page(names))
        self.assertEqual(payload["month"], "2026-12")
        self.assertEqual(payload["dates"], [])
        self.assertEqual(downloaded, [])
        self.assertIn("retaining 0 verified days", log)

    # --- Monatswechsel und Nachberechnung -----------------------------------

    def test_december_backfill_after_november_cache(self):
        """Erster Lauf nach dem Fix: November im Cache, alle Dezember-Tage werden nachberechnet."""
        names = day_names(date(2026, 11, 29), OLD) + day_names(date(2026, 11, 30), OLD) + switch_day_names()
        for d in range(2, 7):
            names += day_names(date(2026, 12, d))
        names += [n for n in day_names(date(2026, 12, 7)) if int(n[31:33]) <= 6]  # 7.12. bis 06:50 UTC
        payload, downloaded, _ = self.run_build(date(2026, 12, 7), cached("2026-11", 30), page(names))

        expected = [f"2026-12-0{d}" for d in range(1, 7)]
        self.assertEqual(payload["month"], "2026-12")
        self.assertEqual(payload["dates"], expected)
        self.assertEqual(payload["data_through"], "2026-12-06")
        self.assertEqual(payload["days_in_month"], 31)
        self.assertFalse(payload["complete"])
        self.assertEqual(payload["regions"]["Deutschland"]["daily"], [12.0] * 6)
        self.assertEqual(payload["regions"]["Hessen"]["running"], [12.0, 24.0, 36.0, 48.0, 60.0, 72.0])
        self.assertEqual(len(downloaded), 6 * 24)
        self.assertEqual(sum(n.endswith("_008.nc") for n in downloaded), 12)
        self.assertFalse(any("202611" in n or "20261207" in n for n in downloaded))

        # Folgelauf: die nachberechneten Tage werden übernommen, nur der 7.12. kommt neu hinzu.
        names += day_names(date(2026, 12, 7))
        payload2, downloaded2, _ = self.run_build(date(2026, 12, 8), payload, page(names))
        self.assertEqual(payload2["dates"], expected + ["2026-12-07"])
        self.assertCountEqual(downloaded2, day_names(date(2026, 12, 7)))

    def test_first_of_month_still_completes_previous_month(self):
        names = [n for d in range(1, 31) for n in day_names(date(2026, 11, d), OLD)]
        names += day_names(date(2026, 12, 1), OLD)[:4]  # frühe Stunden des Folgemonats ignorieren
        payload, downloaded, _ = self.run_build(date(2026, 12, 1), cached("2026-11", 29), page(names))
        self.assertEqual(payload["month"], "2026-11")
        self.assertEqual(len(payload["dates"]), 30)
        self.assertTrue(payload["complete"])
        self.assertEqual(payload["regions"]["Deutschland"]["daily"], [10.0] * 29 + [12.0])
        self.assertCountEqual(downloaded, day_names(date(2026, 11, 30), OLD))

    def test_year_rollover(self):
        dec = [n for d in range(1, 32) for n in day_names(date(2026, 12, d))]
        jan1 = day_names(date(2027, 1, 1))
        with self.subTest("31.12. wird am 1.1. noch dem Dezember zugeordnet"):
            payload, downloaded, _ = self.run_build(date(2027, 1, 1), cached("2026-12", 30), page(dec + jan1[:3]))
            self.assertEqual((payload["month"], payload["data_through"], payload["complete"]), ("2026-12", "2026-12-31", True))
            self.assertCountEqual(downloaded, day_names(date(2026, 12, 31)))
        with self.subTest("2.1. beginnt den Januar neu"):
            payload, downloaded, _ = self.run_build(date(2027, 1, 2), cached("2026-12", 31), page(dec + jan1))
            self.assertEqual((payload["month"], payload["dates"], payload["days_in_month"]), ("2027-01", ["2027-01-01"], 31))
            self.assertCountEqual(downloaded, jan1)


    def test_invalid_raster_uses_valid_official_alternate_revision(self):
        day = date(2026, 12, 1)
        stamp = "202612011250"
        preferred = OLD.format(stamp=stamp, revision="009")
        alternate = NEW.format(stamp=stamp)
        names = day_names(day) + [preferred]
        axis = np.array([0, 1000], dtype=float)
        masks = {r: np.ones((2, 2), dtype=bool) for r in TEST_REGIONS}

        def fake_get(url, **kwargs):
            return page(names).encode() if url == duett.BASE else url.encode()

        def fake_load(blob):
            values = np.nan if blob.decode().endswith(preferred) else 30.0
            return axis, axis, np.full((2, 2), values)

        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(duett, "REGIONS", TEST_REGIONS), \
                patch.object(duett, "get", side_effect=fake_get), \
                patch.object(duett, "load_sdu", side_effect=fake_load), \
                patch.object(duett, "build_masks", return_value=masks), \
                patch.object(duett, "load_states", return_value={}), \
                redirect_stdout(io.StringIO()) as log:
            payload = duett.build(today=date(2026, 12, 2), previous=None, work=Path(tmp), workers=2)
        self.assertEqual(payload["regions"]["Deutschland"]["daily"], [12.0])
        self.assertIn("DUETT valid alternate revision", log.getvalue())
        self.assertIn(alternate, log.getvalue())

    def test_invalid_hours_report_all_timestamps_and_never_fill_zero(self):
        day = date(2026, 12, 1)
        bad = ["202612010050", "202612011250"]
        axis = np.array([0, 1000], dtype=float)
        masks = {r: np.ones((2, 2), dtype=bool) for r in TEST_REGIONS}

        def fake_get(url, **kwargs):
            return page(day_names(day)).encode() if url == duett.BASE else url.encode()

        def fake_load(blob):
            value = np.nan if any(stamp in blob.decode() for stamp in bad) else 30.0
            return axis, axis, np.full((2, 2), value)

        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(duett, "REGIONS", TEST_REGIONS), \
                patch.object(duett, "get", side_effect=fake_get), \
                patch.object(duett, "load_sdu", side_effect=fake_load), \
                patch.object(duett, "build_masks", return_value=masks), \
                patch.object(duett, "load_states", return_value={}), \
                patch.object(duett, "sdk_fallback", side_effect=ValueError("no stations")), \
                redirect_stdout(io.StringIO()) as log:
            with self.assertRaisesRegex(ValueError, ", ".join(bad)):
                duett.build(today=date(2026, 12, 2), previous=None, work=Path(tmp), workers=2)
        for stamp in bad:
            self.assertIn("DUETT rejected " + stamp, log.getvalue())
        self.assertNotIn("DUETT day complete", log.getvalue())


    def test_sdk_fallback_is_whole_day_labelled_and_replaced_when_duett_recovers(self):
        day = date(2026, 12, 1)
        names = day_names(day) + day_names(date(2026, 12, 2))
        axis = np.array([0, 1000], dtype=float)
        masks = {r: np.ones((2, 2), dtype=bool) for r in TEST_REGIONS}
        bad = "202612011250"
        recovery = False
        def fake_get(url, **kwargs):
            return page(names).encode() if url == duett.BASE else url.encode()
        def fake_load(blob):
            v = np.nan if bad in blob.decode() and not recovery else 30.0
            return axis, axis, np.full((2, 2), v)
        estimate = ({r: 2.5 for r in TEST_REGIONS},
                    {"kind": "dwd_sdk_idw", "stations": 100, "min_area_coverage": .95})
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(duett, "REGIONS", TEST_REGIONS), \
                patch.object(duett, "get", side_effect=fake_get), \
                patch.object(duett, "load_sdu", side_effect=fake_load), \
                patch.object(duett, "build_masks", return_value=masks), \
                patch.object(duett, "load_states", return_value={}), \
                patch.object(duett, "sdk_fallback", return_value=estimate) as fallback:
            payload = duett.build(today=date(2026, 12, 3), previous=None, work=Path(tmp), workers=2)
            self.assertEqual(payload["regions"]["Deutschland"]["daily"], [2.5, 12.0])
            self.assertEqual(payload["day_sources"]["2026-12-01"]["failed_duett_hours"], [bad])
            self.assertEqual(fallback.call_count, 1)
            recovery = True
            recovered = duett.build(today=date(2026, 12, 3), previous=payload, work=Path(tmp), workers=2)
            self.assertEqual(recovered["regions"]["Deutschland"]["daily"], [12.0, 12.0])
            self.assertEqual(recovered["day_sources"], {})
            self.assertEqual(fallback.call_count, 1)

    def test_sdk_csv_with_padded_headers_and_missing_values(self):
        import zipfile
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr("produkt_klima_tag_test.txt",
                             "STATIONS_ID; MESS_DATUM; SDK; eor\n1;20261201;2.5;eor\n1;20261202;-999;eor\n")
        self.assertEqual(duett.sdk_day_value(stream.getvalue(), "2026-12-01"), 2.5)
        self.assertIsNone(duett.sdk_day_value(stream.getvalue(), "2026-12-02"))

    def test_sdk_interpolation_requires_local_coverage(self):
        axis_x = np.array([4321000., 4322000.])
        axis_y = np.array([3210000., 3211000.])
        masks = {"Deutschland": np.ones((2, 2), dtype=bool)}
        positions = {"1": (52., 10.), "2": (52.01, 10.01), "3": (52.02, 10.02)}
        with patch.object(duett, "SDK_MIN_STATIONS", 3):
            values, coverage = duett.sdk_interpolate(axis_x, axis_y, masks, positions,
                                                      {k: 2.0 for k in positions})
            self.assertEqual(values["Deutschland"], 2.0)
            self.assertEqual(coverage["Deutschland"], 1.0)
            with self.assertRaisesRegex(ValueError, "coverage"):
                duett.sdk_interpolate(axis_x + 1000000, axis_y, masks, positions,
                                      {k: 2.0 for k in positions})



    def test_2km_replaces_only_bad_hours_and_rechecks_later(self):
        day = date(2026, 12, 1)
        bad = "202612011250"
        alt = "SDU_duett_2km_DE_60min_202612011250.nc"
        names = day_names(day) + [alt]
        axis = np.array([0., 1000.])
        masks = {r: np.ones((2, 2), dtype=bool) for r in TEST_REGIONS}
        repaired = False
        def fake_get(url, **kwargs):
            return page(names).encode() if url == duett.BASE else url.encode()
        def fake_load(blob):
            name = blob.decode()
            v = 60.0 if "_2km_" in name else np.nan if bad in name and not repaired else 30.0
            return axis, axis, np.full((2, 2), v)
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(duett, "REGIONS", TEST_REGIONS), \
                patch.object(duett, "get", side_effect=fake_get), \
                patch.object(duett, "load_sdu", side_effect=fake_load), \
                patch.object(duett, "build_masks", return_value=masks), \
                patch.object(duett, "load_states", return_value={}), \
                patch.object(duett, "remap_duett_2km", side_effect=lambda x,y,f,tx,ty:f), \
                patch.object(duett, "sdk_fallback", side_effect=AssertionError("SDK should not run")):
            payload = duett.build(today=date(2026, 12, 2), previous=None, work=Path(tmp), workers=2)
            self.assertEqual(payload["regions"]["Deutschland"]["daily"], [12.5])
            self.assertEqual(payload["day_sources"]["2026-12-01"]["hours"], {bad: alt})
            repaired = True
            recovered = duett.build(today=date(2026, 12, 2), previous=payload, work=Path(tmp), workers=2)
            self.assertEqual(recovered["regions"]["Deutschland"]["daily"], [12.0])
            self.assertEqual(recovered["day_sources"], {})

    def test_2km_remap_no_extrapolation_or_fill(self):
        from pyproj import Transformer
        transformer = Transformer.from_crs(3034, 3035, always_xy=True)
        px, py = transformer.transform(4000000., 2800000.)
        x = np.array([4000000., 4002000.])
        y = np.array([2800000., 2798000.])
        field = np.array([[30., np.nan], [15., 0.]])
        got = duett.remap_duett_2km(x, y, field, np.array([px, px+1000000.]), np.array([py]))
        self.assertAlmostEqual(got[0, 0], 30.)
        self.assertTrue(np.isnan(got[0, 1]))
        self.assertEqual(duett.source_candidates(page(["SDU_duett_2km_DE_60min_202612011250.nc"]), "202612"), {})
        self.assertEqual(duett.source_candidates(page(["SDU_duett_2km_DE_60min_202612011250.nc"]), "202612", "2km"),
                         {"202612011250": ["SDU_duett_2km_DE_60min_202612011250.nc"]})

if __name__ == "__main__":
    unittest.main()
