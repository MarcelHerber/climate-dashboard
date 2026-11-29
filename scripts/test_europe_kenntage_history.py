import calendar
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import europe_kenntage_history as K
import europe_climate_engine as E


class HistoryTests(unittest.TestCase):
    def test_definitions_match_browser(self):
        root = Path(__file__).resolve().parents[1]
        js = "const k=require('./europa_kenntage.js');console.log(JSON.stringify(Object.entries(k.defs).filter(([a,b])=>b[1]||a==='thaw').map(([a,b])=>a==='thaw'?[a,'b','thaw',0]:[a,b[1]==='tx'?'x':'n',b[2],b[3]*10])));"
        self.assertEqual(json.loads(subprocess.check_output(["node", "-e", js], cwd=root)), [list(x) for x in K.DEFS])

    def test_thresholds(self):
        for i, (_, family, op, threshold) in enumerate(K.DEFS[:-1]):
            r = K.summarize([(threshold, threshold), (None, None)])
            self.assertEqual(r["c"][i], int(op in ("ge", "le")))
            self.assertTrue(K.valid_annual(r, 2))
        r = K.summarize([(1, -1), (0, -1), (1, 0), (1, None), (None, -1)])
        self.assertEqual((r["vx"], r["vn"], r["vb"], r["c"][-1]), (4, 4, 3, 1))

    def test_leap_and_gaps(self):
        ser = E.Series()
        ser.add(2020, 2, 29, 300, -10)
        ser.add(2022, 1, 1, 250, None)
        ser.add(2023, 1, 1, 400, 250)
        years = K.from_series(ser, 2022)
        entry = K.history_entry(years, 2022)
        self.assertEqual(entry["vx"], [1, 0, 1])
        self.assertEqual(entry["vn"], [1, 0, 0])
        self.assertEqual(entry["c"][K.INDICATORS.index("hot")], [1, 0, 0])
        self.assertEqual(entry["c"][-1], [1, 0, 0])

    def test_reject_invalid(self):
        row = K.summarize([(300, -10)])
        row["c"][0] = 2
        self.assertFalse(K.valid_annual(row, 365))
        row = K.summarize([(300, -10)])
        row["vb"] = 2
        self.assertFalse(K.valid_annual(row, 365))

    def test_rollover_replaces_not_adds(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = SimpleNamespace(cache_dir=Path(tmp), forced=lambda _: False)
            old = {"cutoff": 2025, "indicators": K.INDICATORS, "stations": {"A": {2025: K.summarize([(300, 10)])}}}
            K.atomic_pickle(K.cache_path(ctx, "dwd_de", 2025), old)
            K.append_closed_year(ctx, "dwd_de", 2026, {"A": [(1, 1, 300, -10)]}, True)
            K.append_closed_year(ctx, "dwd_de", 2026, {"A": [(1, 1, 200, -10)]}, False)
            new = K.load_history(ctx, "dwd_de", 2026)
            self.assertEqual(new["stations"]["A"][2026]["c"][K.INDICATORS.index("hot")], 0)
            self.assertEqual(new["provisional"], [])
            self.assertEqual(new["stations"]["A"][2025]["c"][K.INDICATORS.index("hot")], 1)


if __name__ == "__main__":
    unittest.main()
