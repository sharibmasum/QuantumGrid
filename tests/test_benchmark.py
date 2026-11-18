"""Tests for the four "Done when" items.
Save as tests/test_benchmark.py. Run from the repo root:
    python -m unittest tests.test_benchmark -v
"""
import os, subprocess, sys, unittest
import pandas as pd
from baselines.benchmark import run_benchmark
from baselines.heuristics import METHODS
from grid.loader import load_grid

# tests/ sits one level below the repo root
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class DoneWhen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):  # item 1: the literal call from the ticket
        cls.df = run_benchmark(load_grid("case14"), seeds=(0, 1))

    def test_1_dataframe_indexed_by_method_with_cost_gap_std(self):
        self.assertIsInstance(self.df, pd.DataFrame)
        self.assertEqual(self.df.index.name, "method")
        for col in ("mean_cost", "mean_gap", "std_gap"):
            self.assertIn(col, self.df.columns)

    def test_2_every_method_plus_qaoa_is_a_row(self):
        self.assertEqual(set(self.df.index), set(METHODS) | {"qaoa"})

    def test_3_deterministic_methods_have_near_zero_std(self):
        std = self.df["std_gap"]
        det, sto = std[["spectral", "kernighan_lin"]], std[["random", "annealing", "qaoa"]]
        self.assertTrue((det < 1e-2).all())  # KL tie-breaking uses seed: allow slack
        self.assertGreater(sto.max(), det.max())

    def test_4_teammate_can_install_and_import(self):
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "requirements.txt")))
        r = subprocess.run([sys.executable, "-c", "import baselines.benchmark"],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()