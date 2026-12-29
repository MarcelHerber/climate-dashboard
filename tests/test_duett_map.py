import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import duett_map as dm


class TestAnnual(unittest.TestCase):
    def test_calendar_fraction(self):
        ref = "1961-1990"
        daily = {"reference_period": ref, "months": {"02": {"regions": {
            "Deutschland": {"running_h": list(range(1, 30))}}}}}
        self.assertEqual(dm.month_fraction(daily, ref, date(2026, 2, 28)), 1)
        self.assertAlmostEqual(dm.month_fraction(daily, ref, date(2024, 2, 28)), 28/29)
        with self.assertRaises(ValueError):
            dm.month_fraction(daily, "1991-2020", date(2026, 2, 28))

    def test_missing_month_and_missing_cells(self):
        a = np.array([[60., 0.], [120., np.nan]])
        b = np.full((2, 2), 30.)
        end = date(2026, 2, 3)
        with patch.object(dm, "SHAPE", (2, 2)), patch.object(dm, "read_month") as read:
            read.return_value = (date(2026, 1, 30), a, {})
            with self.assertRaises(ValueError):
                dm.observed(Path("."), end)
            read.side_effect = [(date(2026, 1, 31), a, {}), (end, b, {"202602010950": "test"})]
            values, replacements = dm.observed(Path("."), end)
        self.assertEqual(replacements, ["202602010950"])
        self.assertEqual(np.frombuffer(dm.encode(values), dtype="<u2").tolist(), [25, 65535, 15, 5])
