"""Country aggregation of the annual threshold history: pipeline checks against brute-force references."""
import calendar
import datetime as dt
import gzip
import json
import pickle
import random
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import europe_anomaly_map as emap
import europe_anomaly_sources as src
import europe_climate_engine as E
import europe_kenntage_history as K

M = K.MISSING
JS = Path(__file__).resolve().parents[1] / "europa_kenntage.js"


def day_list(year):
    d = dt.date(year, 1, 1)
    while d.year == year:
        yield d
        d += dt.timedelta(days=1)


def make_values(seed, years, gap=0.15, ids=("A", "B", "C", "D"), gaps=None):
    """station id -> {date: (tx, tn)} with random gaps (per-station rate in gaps)."""
    rnd = random.Random(seed)
    out = {}
    for sid in ids:
        by = {}
        rate = (gaps or {}).get(sid, gap)
        for y in years:
            for d in day_list(y):
                tx = None if rnd.random() < rate else rnd.randint(-120, 410)
                tn = None if rnd.random() < rate else rnd.randint(-250, 260)
                if rnd.random() < 0.02:
                    tx, tn = rnd.randint(-5, 5), rnd.randint(-5, 5)
                if tx is not None or tn is not None:
                    by[d] = (tx, tn)
        out[sid] = by
    return out


def series_of(values):
    ser = E.Series()
    for d, (tx, tn) in sorted(values.items()):
        ser.add(d.year, d.month, d.day, tx, tn)
    return ser


def write_baseline(ctx, key, cutoff, values_by_station):
    prefix = src.CORE_BUILD_PREFIXES[key]
    ctx.adapters_dir.mkdir(parents=True, exist_ok=True)
    path = ctx.adapters_dir / f"{prefix}_through_{cutoff}_core0_h{src.HOOK_VERSION}.pkl.gz"
    states = {raw: {"_pk": series_of(vals)} for raw, vals in values_by_station.items()}
    with gzip.open(path, "wb") as f:
        pickle.dump({"states": states}, f)
    return path


def reference_year(values, year):
    """Brute force: per calendar day the extremes over stations, plus station counts."""
    days = [d for d in day_list(year)]
    n = len(days)
    ref = {"xmax": [None] * n, "xmin": [None] * n, "nmax": [None] * n, "nmin": [None] * n,
           "thaw": [None] * n, "n": n}
    cnt = dict(nx=0, nn=0, nb=0, gx=0, gn=0, gb=0)
    for vals in values.values():
        vx = vn = vb = 0
        for i, d in enumerate(days):
            tx, tn = vals.get(d, (None, None))
            if tx is not None:
                vx += 1
                ref["xmax"][i] = tx if ref["xmax"][i] is None else max(ref["xmax"][i], tx)
                ref["xmin"][i] = tx if ref["xmin"][i] is None else min(ref["xmin"][i], tx)
            if tn is not None:
                vn += 1
                ref["nmax"][i] = tn if ref["nmax"][i] is None else max(ref["nmax"][i], tn)
                ref["nmin"][i] = tn if ref["nmin"][i] is None else min(ref["nmin"][i], tn)
            if tx is not None and tn is not None:
                vb += 1
                ref["thaw"][i] = max(ref["thaw"][i] or 0, int(tn < 0 < tx))
        for k, v in (("x", vx), ("n", vn), ("b", vb)):
            cnt["n" + k] += v > 0
            cnt["g" + k] += v * 5 >= n * 4
    return ref, cnt


def unpack(row):
    cut = lambda a, e: [None if v == e else v for v in a]
    return {"xmax": cut(row["xmax"], M), "xmin": cut(row["xmin"], K.SENT), "nmax": cut(row["nmax"], M),
            "nmin": cut(row["nmin"], K.SENT), "thaw": [t if v else None for t, v in zip(row["thaw"], row["tvalid"])]}


def station_summaries(values, year):
    """Independent station history rows (summaries) of one year, as the station sidecar holds them."""
    out = []
    for vals in values.values():
        rows = K.from_series(series_of(vals), year)
        if year in rows:
            out.append(rows[year])
    return out


def country_row(values, year, ids=None):
    ids = ids or list(values)
    with tempfile.TemporaryDirectory() as tmp:
        ctx = ctx_for(tmp, year + 1)
        write_baseline(ctx, "dwd_de", year, {s: values[s] for s in ids})
        return K.build_countries(ctx, "dwd_de", year, {s: "DE" for s in ids})["countries"]["DE"][year]


def ctx_for(tmp, year=2026, forced=()):
    return src.Ctx(year=year, cache_dir=Path(tmp), log=lambda m: None, force=frozenset(forced))


class StageCNativeHistoryTests(unittest.TestCase):
    def test_native_stage_c_station_and_country_history(self):
        import europe_anomaly_stage_c as sc
        for key, sid, cc in (("anm_ro", "ANM:15015", "RO"), ("vedur_is", "VEDUR:sj:1475", "IC")):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as tmp:
                ctx = ctx_for(tmp, 2026)
                vals = {dt.date(2025, 1, 1): (10, -5), dt.date(2025, 1, 2): (20, 5)}
                sc.save_history(ctx, key, sc.new_history(2025, {sid: series_of(vals)}, {}, {}))
                hist = K.load_history(ctx, key, 2025)
                self.assertEqual(hist["stations"][sid][2025]["vx"], 2)
                country = K.build_countries(ctx, key, 2025, {sid: cc})["countries"][cc][2025]
                self.assertEqual(country["nx"], 1)
                self.assertEqual(unpack(country)["xmax"][:3], [10, 20, None])


class FoldTests(unittest.TestCase):
    def test_fold_matches_brute_force_including_leap_and_gaps(self):
        years = (2023, 2024, 2025)
        values = make_values(1, years)
        with tempfile.TemporaryDirectory() as tmp:
            ctx = ctx_for(tmp, 2026)
            write_baseline(ctx, "dwd_de", 2025, values)
            data = K.build_countries(ctx, "dwd_de", 2025, {s: "DE" for s in values})
        self.assertEqual(sorted(data["countries"]["DE"]), list(years))
        for y in years:
            ref, cnt = reference_year(values, y)
            row = data["countries"]["DE"][y]
            self.assertEqual(len(row["xmax"]), 366 if calendar.isleap(y) else 365)
            got = unpack(row)
            for k in ("xmax", "xmin", "nmax", "nmin", "thaw"):
                self.assertEqual(got[k], ref[k], f"{y} {k}")
            self.assertEqual({k: row[k] for k in cnt}, cnt, y)
            self.assertTrue(K.valid_country_year(row, ref["n"], 4))

    def test_counts_equal_any_station_definition_for_every_indicator(self):
        values = make_values(2, (2024, 2025))
        with tempfile.TemporaryDirectory() as tmp:
            ctx = ctx_for(tmp, 2026)
            write_baseline(ctx, "dwd_de", 2025, values)
            data = K.build_countries(ctx, "dwd_de", 2025, {s: "DE" for s in values})
        for y in (2024, 2025):
            counts = K.country_counts(data["countries"]["DE"][y])
            for (name, family, op, thr), (count, valid) in zip(K.DEFS, counts):
                events = valid_days = 0
                for d in day_list(y):
                    pairs = [v.get(d, (None, None)) for v in values.values()]
                    if family == "b":
                        both = [(tx, tn) for tx, tn in pairs if tx is not None and tn is not None]
                        if both:
                            valid_days += 1
                            events += any(tn < 0 < tx for tx, tn in both)
                        continue
                    vals = [p[0 if family == "x" else 1] for p in pairs if p[0 if family == "x" else 1] is not None]
                    if not vals:
                        continue
                    valid_days += 1
                    hit = {"ge": lambda v: v >= thr, "lt": lambda v: v < thr, "le": lambda v: v <= thr}[op]
                    events += any(hit(v) for v in vals)
                self.assertEqual((count, valid), (events, valid_days), f"{y} {name}")

    def test_good_share_counts_only_well_covered_stations(self):
        values = make_values(11, (2025,), ids=("A", "B", "C"), gaps={"A": 0.0, "B": 0.5, "C": 0.9})
        row = country_row(values, 2025)
        ref, cnt = reference_year(values, 2025)
        self.assertEqual({k: row[k] for k in cnt}, cnt)
        self.assertEqual((row["nx"], row["gx"]), (3, 1))
        self.assertLess(row["gx"], row["nx"])

    def test_good_share_boundary_is_inclusive(self):
        self.assertTrue(K.good(292, 365))            # exactly 4/5
        self.assertFalse(K.good(291, 365))
        self.assertTrue(K.good(293, 366))            # 292.8 days needed
        self.assertFalse(K.good(292, 366))
        self.assertTrue(K.good(366, 366))
        self.assertFalse(K.good(0, 365))

    def test_values_after_the_cutoff_are_ignored(self):
        values = make_values(12, (2025, 2026), ids=("A",))
        with tempfile.TemporaryDirectory() as tmp:
            ctx = ctx_for(tmp, 2026)
            write_baseline(ctx, "dwd_de", 2025, values)               # series holds 2026 although the cutoff is 2025
            data = K.build_countries(ctx, "dwd_de", 2025, {"A": "DE"})
        self.assertEqual(sorted(data["countries"]["DE"]), [2025])

    def test_stations_without_values_do_not_count(self):
        years = (2025,)
        values = make_values(3, years, ids=("A", "B"))
        values["B"] = {}
        with tempfile.TemporaryDirectory() as tmp:
            ctx = ctx_for(tmp, 2026)
            write_baseline(ctx, "dwd_de", 2025, values)
            data = K.build_countries(ctx, "dwd_de", 2025, {"A": "DE", "B": "DE"})
        self.assertEqual(data["countries"]["DE"][2025]["nx"], 1)

    def test_validator_rejects_inconsistent_rows(self):
        values = make_values(4, (2025,))
        row = country_row(values, 2025)
        ok = lambda r, n=365, m=10: K.valid_country_year(r, n, m)      # members large: only the rule under test fires
        self.assertTrue(ok(row))
        import copy
        def mutate(f):
            r = copy.deepcopy(row)
            f(r)
            return r
        i = next(i for i, v in enumerate(row["xmax"]) if v != M)
        self.assertFalse(ok(mutate(lambda r: r["xmin"].__setitem__(i, r["xmax"][i] + 1))))      # min above max
        self.assertFalse(ok(mutate(lambda r: r["xmin"].__setitem__(i, K.SENT))))                # half-empty day
        self.assertFalse(ok(mutate(lambda r: r["xmax"].__setitem__(i, M))))                     # half-empty day, other side
        self.assertFalse(ok(mutate(lambda r: (r["xmax"].__setitem__(i, K.VALUE_LIMIT + 1), r["xmin"].__setitem__(i, K.VALUE_LIMIT)))))
        self.assertFalse(ok(mutate(lambda r: (r["xmax"].__setitem__(i, -K.VALUE_LIMIT - 1), r["xmin"].__setitem__(i, -K.VALUE_LIMIT - 1)))))
        self.assertFalse(ok(mutate(lambda r: r.__setitem__("gx", r["nx"] + 1))))
        self.assertFalse(ok(mutate(lambda r: r.__setitem__("gn", r["nn"] + 1))))
        self.assertFalse(ok(mutate(lambda r: r.__setitem__("gb", r["nb"] + 1))))
        self.assertFalse(ok(mutate(lambda r: r.__setitem__("nb", min(r["nx"], r["nn"]) + 1))))
        self.assertFalse(ok(mutate(lambda r: r.__setitem__("nx", -1))))
        self.assertFalse(ok(mutate(lambda r: r.__setitem__("nx", 1.0))))
        self.assertFalse(ok(mutate(lambda r: r.__setitem__("nx", 0))))                          # values without station
        self.assertTrue(K.valid_country_year(row, 365, 4))                                      # members == stations
        self.assertFalse(K.valid_country_year(row, 365, 3))                                     # more stations than members
        self.assertFalse(ok(mutate(lambda r: r.__setitem__("thaw", bytes(364)))))               # wrong length
        self.assertFalse(ok(mutate(lambda r: r.__setitem__("xmax", row["xmax"][:364]))))
        self.assertFalse(ok(mutate(lambda r: r.__setitem__("tvalid", bytes(364)))))
        self.assertFalse(ok(mutate(lambda r: r.__setitem__("thaw", bytes(2 if k == 0 else 0 for k in range(365))))))
        j = next(i for i, v in enumerate(row["tvalid"]) if v)
        def thaw_without_validity(r):
            r["thaw"] = bytes(1 if k == j else 0 for k in range(365))
            r["tvalid"] = bytes(0 for _ in range(365)) if False else bytes(1 if row["tvalid"][k] and k != j else 0 for k in range(365))
        self.assertFalse(ok(mutate(thaw_without_validity)))                                     # thaw flag on an invalid day
        def valid_day_without_values(r):
            r["thaw"] = bytes(365)
            r["tvalid"] = bytes(1 if k == j else 0 for k in range(365))
            r["xmax"][j], r["xmin"][j] = M, K.SENT
        self.assertFalse(ok(mutate(valid_day_without_values)))
        def validity_without_stations(r):
            r["nb"] = r["gb"] = 0
        self.assertFalse(ok(mutate(validity_without_stations)))                                 # tvalid set but nb == 0
        def stations_without_validity(r):
            r["thaw"], r["tvalid"] = bytes(365), bytes(365)
        self.assertFalse(ok(mutate(stations_without_validity)))                                 # nb > 0 but no valid day
        self.assertFalse(ok(row, 366))
        self.assertFalse(K.valid_country_year(None, 365))
        self.assertFalse(K.valid_country_year({}, 365))


class CrossCheckTests(unittest.TestCase):
    """cross_check_country binds the country figures to the independent station history of the same stations."""

    def setUp(self):
        self.values = make_values(21, (2025,), ids=("A", "B", "C"), gaps={"A": 0.0, "B": 0.3, "C": 0.6})
        self.row = country_row(self.values, 2025)
        self.rows = station_summaries(self.values, 2025)
        self.names = {name: i for i, (name, *_rest) in enumerate(K.DEFS)}

    def check(self, row=None, rows=None):
        K.cross_check_country("DE", 2025, row or self.row, self.rows if rows is None else rows)

    def test_consistent_input_passes(self):
        self.check()

    def test_single_station_country_equals_the_station(self):
        v = {"A": self.values["A"]}
        K.cross_check_country("DE", 2025, country_row(v, 2025), station_summaries(v, 2025))

    def test_event_days_above_the_sum_of_stations_fail(self):
        import copy
        rows = copy.deepcopy(self.rows)
        i = self.names["summer"]
        self.assertGreater(K.country_counts(self.row)[i][0], 0)
        for r in rows:
            r["c"][i] = 0
        with self.assertRaisesRegex(ValueError, "outside the station range"):
            self.check(rows=rows)

    def test_event_days_below_one_station_fail(self):
        import copy
        rows = copy.deepcopy(self.rows)
        i = self.names["summer"]
        rows[0]["c"][i] = K.country_counts(self.row)[i][0] + 1
        with self.assertRaisesRegex(ValueError, "outside the station range"):
            self.check(rows=rows)

    def test_valid_days_outside_the_station_range_fail(self):
        import copy
        low, high = copy.deepcopy(self.rows), copy.deepcopy(self.rows)
        for r in low:
            r["vx"] = 0
            r["vb"] = 0
        high[0]["vx"] = K.country_counts(self.row)[self.names["ice"]][1] + 1
        for rows in (low, high):
            with self.assertRaisesRegex(ValueError, "valid days"):
                self.check(rows=rows)

    def test_station_counts_must_match_the_history(self):
        for key in ("nx", "nn", "nb", "gx", "gn", "gb"):
            row = dict(self.row)
            row[key] = row[key] + 1 if row[key] < 3 else row[key] - 1
            with self.assertRaisesRegex(ValueError, "station counts"):
                self.check(row=row)

    def test_values_without_member_stations_fail(self):
        with self.assertRaisesRegex(ValueError, "without any member station"):
            self.check(rows=[])

    def test_events_above_valid_days_fail(self):
        row = dict(self.row)
        row["thaw"] = bytes(1 for _ in row["thaw"])
        with self.assertRaises(ValueError):
            self.check(row=row)


class CacheTests(unittest.TestCase):
    def test_year_close_equals_baseline_rebuild(self):
        """Appending the closing year to the 2025 sidecar must equal a baseline that already contains 2026."""
        values = make_values(5, (2024, 2025, 2026), ids=("A", "B", "C"))
        old = {s: {d: v for d, v in vals.items() if d.year <= 2025} for s, vals in values.items()}
        country_of = {"A": "DE", "B": "DE", "C": "DE"}
        days = {}
        for s, vals in values.items():
            rows = [(d.month, d.day, tx, tn) for d, (tx, tn) in sorted(vals.items()) if d.year == 2026]
            if rows:
                days[s] = rows
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as tmp2:
            ctx = ctx_for(tmp, 2027)
            write_baseline(ctx, "dwd_de", 2025, old)
            K.load_history(ctx, "dwd_de", 2025)
            K.load_countries(ctx, "dwd_de", 2025, country_of)
            K.append_closed_year(ctx, "dwd_de", 2026, days, False)
            K.append_closed_year(ctx, "dwd_de", 2026, days, False)          # rerun: replaced, never added
            appended = K.load_countries(ctx, "dwd_de", 2026, country_of)
            ctx2 = ctx_for(tmp2, 2027)
            write_baseline(ctx2, "dwd_de", 2026, values)
            rebuilt = K.build_countries(ctx2, "dwd_de", 2026, country_of)
        for y in (2024, 2025, 2026):
            self.assertEqual(appended["countries"]["DE"][y], rebuilt["countries"]["DE"][y], y)

    def test_year_close_skips_unknown_stations_and_reports_missing_sidecar(self):
        values = make_values(6, (2025, 2026), ids=("A",))
        old = {"A": {d: v for d, v in values["A"].items() if d.year == 2025}}
        days = {"A": [(d.month, d.day, tx, tn) for d, (tx, tn) in sorted(values["A"].items()) if d.year == 2026],
                "NEW": [(1, 1, 100, 0)]}
        with tempfile.TemporaryDirectory() as tmp:
            ctx = ctx_for(tmp, 2027)
            with self.assertRaises(FileNotFoundError):
                K.append_closed_countries(ctx, "dwd_de", 2026, days)
            write_baseline(ctx, "dwd_de", 2025, old)
            K.load_countries(ctx, "dwd_de", 2025, {"A": "DE"})
            K.append_closed_countries(ctx, "dwd_de", 2026, days)
            data = K._read_countries_cache(K.countries_cache_path(ctx, "dwd_de", 2026), "dwd_de", 2026)
            self.assertEqual(sorted(data["countries"]), ["DE"])          # the unknown station formed no country
            self.assertEqual(data["country_of"], {"A": "DE"})
            self.assertEqual(data["countries"]["DE"][2026]["nx"], 1)

    def test_year_close_rejects_impossible_values_and_dates(self):
        values = make_values(7, (2025,), ids=("A",))
        with tempfile.TemporaryDirectory() as tmp:
            ctx = ctx_for(tmp, 2027)
            write_baseline(ctx, "dwd_de", 2025, values)
            K.load_countries(ctx, "dwd_de", 2025, {"A": "DE"})
            for rows in ([(1, 1, 99999, 0)], [(2, 29, 100, 0)], [(1, 1, 10.5, 0)]):
                with self.assertRaises(ValueError):
                    K.append_closed_countries(ctx, "dwd_de", 2026, {"A": rows})
            self.assertFalse(K.countries_cache_path(ctx, "dwd_de", 2026).exists())

    def test_year_close_failure_keeps_station_history(self):
        values = make_values(8, (2025,), ids=("A",))
        with tempfile.TemporaryDirectory() as tmp:
            ctx = ctx_for(tmp, 2027)
            write_baseline(ctx, "dwd_de", 2025, values)
            K.load_history(ctx, "dwd_de", 2025)                      # no country sidecar exists
            K.append_closed_year(ctx, "dwd_de", 2026, {"A": [(1, 1, 300, -10)]}, True)
            new = K.load_history(ctx, "dwd_de", 2026)
            self.assertEqual(new["provisional"], [2026])
            self.assertEqual(new["stations"]["A"][2026]["c"][K.INDICATORS.index("hot")], 1)
            self.assertFalse(K.countries_cache_path(ctx, "dwd_de", 2026).exists())

    def test_membership_rules(self):
        values = make_values(9, (2025,), ids=("A", "B", "C"))
        with tempfile.TemporaryDirectory() as tmp:
            ctx = ctx_for(tmp, 2026)
            path = write_baseline(ctx, "dwd_de", 2025, values)
            first = K.load_countries(ctx, "dwd_de", 2025, {"A": "DE", "B": "DE"})
            self.assertEqual(first["countries"]["DE"][2025]["nx"], 2)
            # new station and baseline present: rebuilt, the new station is included
            again = K.load_countries(ctx, "dwd_de", 2025, {"A": "DE", "B": "DE", "C": "DE"})
            self.assertEqual(again["countries"]["DE"][2025]["nx"], 3)
            # new station and baseline gone: the sidecar stays, the new station has no country history
            path.unlink()
            kept = K.load_countries(ctx, "dwd_de", 2025, {"A": "DE", "B": "DE", "C": "DE", "D": "DE"})
            self.assertEqual(kept["countries"]["DE"][2025]["nx"], 3)
            # a station left the export or changed country and the baseline is gone: refused, not silently used
            with self.assertRaises(FileNotFoundError):
                K.load_countries(ctx, "dwd_de", 2025, {"A": "DE", "B": "DE"})
            with self.assertRaises(FileNotFoundError):
                K.load_countries(ctx, "dwd_de", 2025, {"A": "XX", "B": "DE", "C": "DE"})

    def test_forced_baseline_rebuilds_the_sidecar(self):
        old = make_values(13, (2025,), ids=("A",))
        new = make_values(14, (2025,), ids=("A",))
        with tempfile.TemporaryDirectory() as tmp:
            ctx = ctx_for(tmp, 2026)
            write_baseline(ctx, "dwd_de", 2025, old)
            first = K.load_countries(ctx, "dwd_de", 2025, {"A": "DE"})
            write_baseline(ctx, "dwd_de", 2025, new)
            cached = K.load_countries(ctx, "dwd_de", 2025, {"A": "DE"})
            self.assertEqual(cached["countries"]["DE"][2025], first["countries"]["DE"][2025])
            forced = K.load_countries(ctx_for(tmp, 2026, forced=("dwd_de",)), "dwd_de", 2025, {"A": "DE"})
            self.assertNotEqual(forced["countries"]["DE"][2025], first["countries"]["DE"][2025])
            self.assertEqual(unpack(forced["countries"]["DE"][2025])["xmax"], reference_year(new, 2025)[0]["xmax"])

    def test_sidecar_of_another_source_or_cutoff_is_not_used(self):
        values = make_values(15, (2025,), ids=("A",))
        with tempfile.TemporaryDirectory() as tmp:
            ctx = ctx_for(tmp, 2026)
            write_baseline(ctx, "dwd_de", 2025, values)
            K.load_countries(ctx, "dwd_de", 2025, {"A": "DE"})
            path = K.countries_cache_path(ctx, "dwd_de", 2025)
            self.assertIsNotNone(K._read_countries_cache(path, "dwd_de", 2025))
            self.assertIsNone(K._read_countries_cache(path, "meteofrance_fr", 2025))
            self.assertIsNone(K._read_countries_cache(path, "dwd_de", 2024))
            with gzip.open(path, "rb") as f:
                payload = pickle.load(f)
            for patch in ({"indicators": ["x"]}, {"version": 99}, {"country_of": None}, {"countries": []}):
                with gzip.open(path, "wb") as f:
                    pickle.dump({**payload, **patch}, f)
                self.assertIsNone(K._read_countries_cache(path, "dwd_de", 2025), patch)

    def test_corrupt_sidecar_is_rebuilt_not_trusted(self):
        values = make_values(10, (2025,), ids=("A",))
        with tempfile.TemporaryDirectory() as tmp:
            ctx = ctx_for(tmp, 2026)
            write_baseline(ctx, "dwd_de", 2025, values)
            K.load_countries(ctx, "dwd_de", 2025, {"A": "DE"})
            path = K.countries_cache_path(ctx, "dwd_de", 2025)
            path.write_bytes(b"not a pickle")
            data = K.load_countries(ctx, "dwd_de", 2025, {"A": "DE"})
            self.assertEqual(data["countries"]["DE"][2025]["nx"], 1)
            other = K._read_countries_cache(path, "dwd_de", 2024)
            self.assertIsNone(other)


class ExportFixture:
    """A tiny but complete export directory plus matching adapter baselines (clearly synthetic test data)."""

    def __init__(self, tmp, year=2026, through="2026-01-20"):
        self.tmp, self.year = Path(tmp), year
        self.root = self.tmp / "out"
        self.ctx = ctx_for(self.tmp / "cache", year)
        self.through = through
        self.values = {}

    def build(self, spec, hist_years=(2024, 2025), baseline_through=None, no_history=()):
        """spec: list of (key, country, [station ids]). Writes baselines, stations, calendar, index.
        no_history: stations that are in the export (and have current values) but not in any baseline."""
        baseline_through = baseline_through or max(hist_years)
        stations, sources = [], []
        rnd_seed = 100
        current = {}
        for key, cc, ids in spec:
            if key not in [s["key"] for s in sources]:
                sources.append({"key": key, "label": key})
        by_key = {}
        for key, cc, ids in spec:
            for sid in ids:
                stations.append([sid, sid, 50.0, 10.0, 100, cc, [s["key"] for s in sources].index(key), "2026-01-20"])
                rnd_seed += 1
                vals = make_values(rnd_seed, tuple(sorted(set(hist_years) | {self.year})), ids=(sid,))[sid]
                self.values[sid] = vals
                if sid not in no_history:
                    by_key.setdefault(key, {})[sid] = {d: v for d, v in vals.items() if d.year <= baseline_through}
        for key, vals in by_key.items():
            write_baseline(self.ctx, key, baseline_through, vals)
        sid_text = "synthetic-test-id"
        fields = ["idx", "tx", "tn"]
        days = {}
        through = dt.date.fromisoformat(self.through)
        for d in day_list(self.year):
            if d > through + dt.timedelta(days=2):      # the real export also holds days after data_through
                break
            rows = []
            for j, st in enumerate(stations):
                v = self.values[st[0]].get(d)
                if v is not None:
                    rows.append([j, v[0], v[1]])
            days[d.strftime("%m-%d")] = rows
        (self.root / "calendar").mkdir(parents=True)
        for md, rows in days.items():
            emap._gz_json(self.root / "calendar" / f"{md}.json.gz",
                          {"stations_id": sid_text, "date": f"{self.year}-{md}", "rows": rows})
        emap._gz_json(self.root / "stations.json.gz", {
            "stations_id": sid_text, "fields": ["id", "name", "lat", "lon", "elev", "country", "source", "last_date"],
            "sources": sources, "stations": stations})
        index = {"ready": True, "year": self.year, "stations_id": sid_text, "data_through": self.through,
                 "fields": fields, "day_station_counts": {md: len(r) for md, r in days.items()},
                 "station_count": len(stations)}
        (self.root / "index.json").write_text(json.dumps(index), encoding="utf-8")
        return self

    def gz(self, rel):
        with gzip.open(self.root / rel, "rt", encoding="utf-8") as f:
            return json.load(f)

    def index(self):
        return json.loads((self.root / "index.json").read_text(encoding="utf-8"))


class ExportTests(unittest.TestCase):
    def export(self, tmp, spec, **kw):
        fx = ExportFixture(tmp).build(spec, **kw)
        info = K.write_export(fx.root, fx.ctx)
        return fx, info

    def test_end_to_end_files_match_brute_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx, info = self.export(tmp, [("dwd_de", "DE", ["A", "B", "C"]), ("meteofrance_fr", "FR", ["F1", "F2"])])
            c = info["countries"]
            self.assertEqual((c["countries"], c["skipped"], c["first_year"], c["last_year"]), (2, {}, 2024, 2025))
            self.assertEqual(fx.index()["kenntage"]["countries"], c)
            meta = fx.gz(c["meta"])
            self.assertEqual(meta["stations_id"], fx.index()["stations_id"])
            self.assertEqual(meta["series"], list(K.COUNTRY_SERIES))
            self.assertEqual(sorted(meta["countries"]), ["DE", "FR"])
            self.assertEqual(meta["countries"]["DE"]["source"], "dwd_de")
            for cc, ids in (("DE", ["A", "B", "C"]), ("FR", ["F1", "F2"])):
                vals = {s: fx.values[s] for s in ids}
                for name, ref_key in (("tx_max", "xmax"), ("tx_min", "xmin"), ("tn_max", "nmax"),
                                      ("tn_min", "nmin"), ("thaw", "thaw")):
                    f = fx.gz(f"{c['dir']}{cc}.{name}.json.gz")
                    self.assertEqual((f["country"], f["series"], f["y0"], f["last_year"]), (cc, name, 2024, 2025))
                    for t, y in enumerate((2024, 2025)):
                        ref, cnt = reference_year(vals, y)
                        self.assertEqual(f["years"][t], ref[ref_key], f"{cc} {name} {y}")
                m = meta["countries"][cc]
                for t, y in enumerate((2024, 2025)):
                    ref, cnt = reference_year(vals, y)
                    for k in cnt:
                        self.assertEqual(m[k][t], cnt[k], f"{cc} {k} {y}")
                    self.assertEqual(m["dx"][t], sum(v is not None for v in ref["xmax"]))
                    self.assertEqual(m["dn"][t], sum(v is not None for v in ref["nmax"]))
                    self.assertEqual(m["db"][t], sum(v is not None for v in ref["thaw"]))
                self.assertEqual((m["stations_total"], m["stations_history"]), (len(ids), len(ids)))
            cur = fx.gz(c["current"])
            self.assertEqual((cur["year"], cur["through"]), (2026, "2026-01-20"))
            for cc, ids in (("DE", ["A", "B", "C"]), ("FR", ["F1", "F2"])):
                vals = {s: {d: v for d, v in fx.values[s].items() if d.year == 2026 and d <= dt.date(2026, 1, 20)}
                        for s in ids}
                ref_all = {k: [None] * 20 for k in ("xmax", "xmin", "nmax", "nmin", "thaw")}
                for i in range(20):
                    d = dt.date(2026, 1, 1 + i)
                    pairs = [v[d] for v in vals.values() if d in v]
                    tx = [p[0] for p in pairs if p[0] is not None]
                    tn = [p[1] for p in pairs if p[1] is not None]
                    both = [p for p in pairs if p[0] is not None and p[1] is not None]
                    if tx:
                        ref_all["xmax"][i], ref_all["xmin"][i] = max(tx), min(tx)
                    if tn:
                        ref_all["nmax"][i], ref_all["nmin"][i] = max(tn), min(tn)
                    if both:
                        ref_all["thaw"][i] = int(any(b < 0 < a for a, b in both))
                got = cur["countries"][cc]
                for name, ref_key in (("tx_max", "xmax"), ("tx_min", "xmin"), ("tn_max", "nmax"),
                                      ("tn_min", "nmin"), ("thaw", "thaw")):
                    self.assertEqual(got[name], ref_all[ref_key], f"{cc} current {name}")
                self.assertEqual(got["stations_total"], len(ids))

    def test_two_countries_in_one_source_and_station_without_history(self):
        spec = [("dwd_de", "DE", ["A", "B", "X"]), ("ghcn_rest", "PL", ["P1", "P2"]), ("ghcn_rest", "RO", ["R1"])]
        with tempfile.TemporaryDirectory() as tmp:
            fx = ExportFixture(tmp).build(spec, no_history=("X",))
            info = K.write_export(fx.root, fx.ctx)
            c = info["countries"]
            self.assertEqual(c["skipped"], {})
            meta = fx.gz(c["meta"])["countries"]
            self.assertEqual(sorted(meta), ["DE", "PL", "RO"])
            self.assertEqual((meta["DE"]["stations_total"], meta["DE"]["stations_history"]), (3, 2))
            self.assertEqual((meta["PL"]["stations_total"], meta["PL"]["stations_history"]), (2, 2))
            self.assertEqual((meta["RO"]["stations_total"], meta["RO"]["stations_history"]), (1, 1))
            for cc, ids in (("DE", ["A", "B"]), ("PL", ["P1", "P2"]), ("RO", ["R1"])):
                ref, cnt = reference_year({s: fx.values[s] for s in ids}, 2025)
                self.assertEqual(fx.gz(f"{c['dir']}{cc}.tx_max.json.gz")["years"][1], ref["xmax"], cc)
                self.assertEqual(meta[cc]["nx"][1], cnt["nx"], cc)
            cur = fx.gz(c["current"])["countries"]
            self.assertEqual(cur["DE"]["stations_total"], 3)                 # current year counts every export station
            self.assertEqual(cur["DE"]["nx"], 3)
            self.assertEqual(meta["DE"]["nx"][1], 2)                         # history only the stations with history

    def test_year_rollover_through_the_export(self):
        """Country history after a (provisional) year close, exported for the following year."""
        spec = [("dwd_de", "DE", ["A", "B"])]
        with tempfile.TemporaryDirectory() as tmp:
            fx = ExportFixture(tmp, year=2027, through="2027-01-20")
            fx.build(spec, hist_years=(2025, 2026), baseline_through=2025)
            ctx = fx.ctx
            K.load_history(ctx, "dwd_de", 2025)
            K.load_countries(ctx, "dwd_de", 2025, {"A": "DE", "B": "DE"})
            days = {s: [(d.month, d.day, tx, tn) for d, (tx, tn) in sorted(fx.values[s].items()) if d.year == 2026]
                    for s in ("A", "B")}
            K.append_closed_year(ctx, "dwd_de", 2026, days, True)
            info = K.write_export(fx.root, ctx)
            c = info["countries"]
            self.assertEqual((c["first_year"], c["last_year"], c["skipped"]), (2025, 2026, {}))
            meta = fx.gz(c["meta"])["countries"]["DE"]
            self.assertEqual(meta["provisional"], [2026])
            vals = {s: fx.values[s] for s in ("A", "B")}
            for t, y in enumerate((2025, 2026)):
                ref, cnt = reference_year(vals, y)
                self.assertEqual(fx.gz(f"{c['dir']}DE.tx_max.json.gz")["years"][t], ref["xmax"], y)
                self.assertEqual(meta["nx"][t], cnt["nx"], y)

    def test_station_files_unchanged_by_country_code(self):
        """History/current station files must not depend on the country feature."""
        with tempfile.TemporaryDirectory() as tmp:
            fx, info = self.export(tmp, [("dwd_de", "DE", ["A", "B"])])
            hist = fx.gz(info["history"])
            cur = fx.gz(info["current"])
            self.assertEqual(sorted(hist["stations"]), ["0", "1"])
            self.assertEqual(sorted(cur["stations"]), ["0", "1"])
            self.assertEqual(hist["last_year"], 2025)
            again = K.write_export(fx.root, fx.ctx)
            self.assertEqual(again, info)

    def test_deterministic_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx, info = self.export(tmp, [("dwd_de", "DE", ["A", "B"])])
            names = [info["countries"]["meta"], info["countries"]["current"]] + \
                    [f"{info['countries']['dir']}DE.{s}.json.gz" for s in K.COUNTRY_SERIES]
            before = {n: (fx.root / n).read_bytes() for n in names}
            K.write_export(fx.root, fx.ctx)
            self.assertEqual(before, {n: (fx.root / n).read_bytes() for n in names})

    def test_missing_country_baseline_is_reported_not_hidden(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = ExportFixture(tmp).build([("dwd_de", "DE", ["A"]), ("meteofrance_fr", "FR", ["F1"])])
            K.load_history(fx.ctx, "meteofrance_fr", 2025)           # station sidecar exists ...
            for p in fx.ctx.adapters_dir.glob("meteofrance_*"):      # ... but the baseline is gone and no country sidecar
                p.unlink()
            info = K.write_export(fx.root, fx.ctx)
            self.assertEqual(info["coverage"]["meteofrance_fr"]["available"], 1)    # station history still works
            c = info["countries"]
            self.assertEqual(sorted(c["skipped"]), ["FR"])
            self.assertIn("adapter baseline", c["skipped"]["FR"])
            self.assertEqual(sorted(fx.gz(c["meta"])["countries"]), ["DE"])
            self.assertFalse((fx.root / "kenntage/countries/FR.tx_max.json.gz").exists())

    def test_country_failure_is_isolated_and_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = ExportFixture(tmp).build([("dwd_de", "DE", ["A", "B"]), ("meteofrance_fr", "FR", ["F1"])])
            # both station sidecars exist; the FR country build is made to fail
            K.load_history(fx.ctx, "meteofrance_fr", 2025)
            real = K.build_countries
            def broken(ctx, key, cutoff, country_of):
                if key == "meteofrance_fr":
                    raise ValueError("synthetic failure")
                return real(ctx, key, cutoff, country_of)
            K.build_countries = broken
            try:
                info = K.write_export(fx.root, fx.ctx)
            finally:
                K.build_countries = real
            c = info["countries"]
            self.assertEqual(c["countries"], 1)
            self.assertIn("FR", c["skipped"])
            self.assertIn("synthetic failure", c["skipped"]["FR"])
            self.assertEqual(sorted(fx.gz(c["meta"])["countries"]), ["DE"])
            self.assertEqual(fx.gz(c["meta"])["skipped"], c["skipped"])
            self.assertFalse((fx.root / "kenntage/countries/FR.tx_max.json.gz").exists())

    def test_all_countries_failing_reports_error_and_keeps_station_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = ExportFixture(tmp).build([("dwd_de", "DE", ["A"])])
            real = K.build_countries
            K.build_countries = lambda *a, **k: (_ for _ in ()).throw(ValueError("synthetic failure"))
            try:
                info = K.write_export(fx.root, fx.ctx)
            finally:
                K.build_countries = real
            self.assertNotIn("countries", info)
            self.assertIn("synthetic failure", info["countries_error"])
            self.assertTrue((fx.root / info["history"]).exists() and (fx.root / info["current"]).exists())
            self.assertFalse((fx.root / "kenntage/countries.json.gz").exists())
            self.assertEqual(fx.index()["kenntage"]["countries_error"], info["countries_error"])

    def test_country_in_two_sources_is_not_merged(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx, info = self.export(tmp, [("dwd_de", "DE", ["A"]), ("meteofrance_fr", "DE", ["F1"])])
            self.assertNotIn("countries", info)
            self.assertIn("mehreren Quellen", info["countries_error"])
            self.assertTrue((fx.root / info["history"]).exists())

    def test_two_sources_one_shared_country_other_countries_survive(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx, info = self.export(tmp, [("dwd_de", "DE", ["A"]), ("meteofrance_fr", "DE", ["F1"]),
                                         ("ghcn_rest", "PL", ["P1"])])
            c = info["countries"]
            self.assertEqual(sorted(c["skipped"]), ["DE"])
            self.assertIn("mehreren Quellen", c["skipped"]["DE"])
            self.assertEqual(sorted(fx.gz(c["meta"])["countries"]), ["PL"])

    def test_cross_check_blocks_a_tampered_country_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = ExportFixture(tmp).build([("dwd_de", "DE", ["A", "B"]), ("meteofrance_fr", "FR", ["F1"])])
            K.load_history(fx.ctx, "dwd_de", 2025)
            K.load_history(fx.ctx, "meteofrance_fr", 2025)
            real = K.build_countries
            def tampered(ctx, key, cutoff, country_of):
                data = real(ctx, key, cutoff, country_of)
                if key == "dwd_de":
                    row = data["countries"]["DE"][2025]
                    for i, v in enumerate(row["xmax"]):                             # every observed day extremely hot
                        if v != M:
                            row["xmax"][i] = max(v, 400)
                return data
            K.build_countries = tampered
            try:
                info = K.write_export(fx.root, fx.ctx)
            finally:
                K.build_countries = real
            c = info["countries"]
            self.assertEqual(sorted(c["skipped"]), ["DE"])
            self.assertIn("station range", c["skipped"]["DE"])
            self.assertEqual(sorted(fx.gz(c["meta"])["countries"]), ["FR"])

    def test_validator_blocks_an_inconsistent_country_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = ExportFixture(tmp).build([("dwd_de", "DE", ["A", "B"]), ("meteofrance_fr", "FR", ["F1"])])
            real = K.build_countries
            def tampered(ctx, key, cutoff, country_of):
                data = real(ctx, key, cutoff, country_of)
                if key == "meteofrance_fr":
                    row = data["countries"]["FR"][2025]
                    i = next(i for i, v in enumerate(row["xmax"]) if v != M)
                    row["xmin"][i] = row["xmax"][i] + 1                           # minimum above maximum
                return data
            K.build_countries = tampered
            try:
                info = K.write_export(fx.root, fx.ctx)
            finally:
                K.build_countries = real
            c = info["countries"]
            self.assertEqual(sorted(c["skipped"]), ["FR"])
            self.assertIn("inkonsistente", c["skipped"]["FR"])
            self.assertEqual(sorted(fx.gz(c["meta"])["countries"]), ["DE"])

    def test_current_only_when_through_is_set_and_never_future(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx, info = self.export(tmp, [("dwd_de", "DE", ["A"])])
            cur = fx.gz(info["countries"]["current"])
            self.assertEqual(len(cur["countries"]["DE"]["tx_max"]), 20)
            self.assertEqual(len(fx.gz("calendar/01-22.json.gz")["rows"]) > 0 or 1, 1)   # later days exist in the export
            self.assertIn("01-22", fx.index()["day_station_counts"])
            station_cur = fx.gz(info["current"])["stations"]
            self.assertTrue(all(row["vx"] <= 20 for row in station_cur.values()))

    def test_synthetic_export_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = ExportFixture(tmp).build([("dwd_de", "DE", ["A"])])
            idx = fx.index()
            idx["synthetic"] = True
            (fx.root / "index.json").write_text(json.dumps(idx), encoding="utf-8")
            with self.assertRaises(ValueError):
                K.write_export(fx.root, fx.ctx)
            self.assertFalse((fx.root / "kenntage").exists())


NODE_COUNT = r"""
const K = require(process.argv[1]);
const groups = JSON.parse(require("fs").readFileSync(0, "utf8"));
console.log(JSON.stringify(groups.map(g => g.cases.map(c => {
  const spec = K.countrySpec(c.kind, c.custom || null, K.defs);
  const sel = K.countrySelector(spec);
  return sel ? [sel.series, ...Object.values(K.countDays(g.lists[sel.series], sel)).slice(0, 2)] : null;
}))));
"""


@unittest.skipIf(shutil.which("node") is None, "node is required for the cross-language check")
class CrossLanguageTests(unittest.TestCase):
    """The page counts event days from the exported series (europa_kenntage.js); the pipeline wrote them in Python.
    Both must agree with the brute-force definition "a day counts if at least one station reached the threshold"."""

    @classmethod
    def setUpClass(cls):
        cls.groups, cls.expected = [], []
        rnd = random.Random(2026)
        for seed, year in ((21, 2023), (22, 2024), (23, 2025), (24, 2000)):
            values = make_values(seed, (year,), ids=("A", "B", "C", "D", "E"), gaps={"A": 0.05, "B": 0.3, "C": 0.6, "D": 0.97, "E": 0.15})
            with tempfile.TemporaryDirectory() as tmp:
                ctx = ctx_for(tmp, 2026)
                write_baseline(ctx, "dwd_de", 2025, values)
                row = K.build_countries(ctx, "dwd_de", 2025, {s: "DE" for s in values})["countries"]["DE"][year]
            n = len(row["xmax"])
            cases, expected = [], []
            for i, (name, family, op, thr) in enumerate(K.DEFS):
                cases.append({"kind": name})
                expected.append(("thaw" if family == "b" else None, K.country_counts(row)[i]))
            for _ in range(60):
                param = rnd.choice(("tx", "tn"))
                op = rnd.choice(("ge", "gt", "le", "lt"))
                tenths = rnd.choice((rnd.randint(-250, 400), 0, 100, 300, -50))
                if rnd.random() < 0.3:                       # exactly a value of the data: > and ≥ differ
                    day = next((v for vals in values.values() for v in vals.values() if v[0 if param == "tx" else 1] is not None), None)
                    tenths = day[0 if param == "tx" else 1] if day else tenths
                cases.append({"kind": "custom", "custom": {"param": param, "op": op, "threshold": tenths / 10}})
                expected.append((None, cls.brute(values, year, param, op, tenths)))
            cls.groups.append({"lists": K.series_lists(row, n), "cases": cases})
            cls.expected.append(expected)
        r = subprocess.run(["node", "-e", NODE_COUNT, str(JS)], input=json.dumps(cls.groups), capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr)
        cls.got = json.loads(r.stdout)

    @staticmethod
    def brute(values, year, param, op, tenths):
        cmp = {"ge": lambda v: v >= tenths, "gt": lambda v: v > tenths, "le": lambda v: v <= tenths, "lt": lambda v: v < tenths}[op]
        count = valid = 0
        for d in day_list(year):
            vals = [v[0 if param == "tx" else 1] for v in (vv.get(d, (None, None)) for vv in values.values())]
            vals = [v for v in vals if v is not None]
            if vals:
                valid += 1
                count += any(cmp(v) for v in vals)
        return (count, valid)

    def test_predefined_indicators_page_equals_pipeline(self):
        for g, (cases, expected, got) in enumerate(zip(self.groups, self.expected, self.got)):
            for case, exp, res in zip(cases["cases"], expected, got):
                if case["kind"] == "custom":
                    continue
                self.assertIsNotNone(res, case)
                self.assertEqual(tuple(res[1:]), exp[1], f"year group {g} {case['kind']}")

    def test_free_thresholds_page_equals_brute_force(self):
        checked = 0
        for g, (cases, expected, got) in enumerate(zip(self.groups, self.expected, self.got)):
            for case, exp, res in zip(cases["cases"], expected, got):
                if case["kind"] != "custom":
                    continue
                self.assertIsNotNone(res, case)
                self.assertEqual(tuple(res[1:]), exp[1], f"year group {g} {case['custom']}")
                checked += 1
        self.assertEqual(checked, 240)

    def test_samples_are_not_trivial(self):
        """Guard against a vacuous comparison: events and valid days differ across cases and years."""
        flat = [tuple(r[1:]) for got in self.got for r in got if r]
        self.assertGreater(len({c for c, _ in flat}), 20)
        self.assertTrue(any(0 < c < v for c, v in flat))
        self.assertTrue(any(c == 0 for c, v in flat) and any(c == v for c, v in flat if v))


if __name__ == "__main__":
    unittest.main()
