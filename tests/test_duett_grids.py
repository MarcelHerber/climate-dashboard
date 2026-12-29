import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import duett_grids as grid


class TestGrid(unittest.TestCase):
    def test_empty_hours_never_count_as_zero(self):
        mask = np.ones(grid.SHAPE, bool)
        with self.assertRaises(ValueError):
            grid.decode_hour("missing", lambda *args: [], mask)

    def test_fill_only_holes_and_keep_valid_zero(self):
        mask = np.ones(grid.SHAPE, bool)
        a = np.zeros(grid.SHAPE, np.float32)
        a[0, 0] = np.nan
        b = np.full_like(a, 42.)
        with patch.object(grid, "load_sdu", return_value=(grid.X, grid.Y, a)), \
                patch.object(grid, "remap_duett_2km", return_value=b):
            v, src = grid.decode_hour("hour", lambda k, r: [(r, b"")], mask)
        self.assertEqual(src, "2km")
        self.assertEqual(v[0, 0], 42.)
        self.assertEqual(v[0, 1], 0.)

    def test_grid_mismatch(self):
        with patch.object(grid, "load_sdu", return_value=(grid.X, grid.Y[::-1], None)):
            with self.assertRaises(ValueError):
                grid.decode_hour("hour", lambda k, r: [("bad", b"")] if r == "1km" else [],
                                 np.ones(grid.SHAPE, bool))
