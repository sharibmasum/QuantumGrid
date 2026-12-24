"""Tests for the case30 ticket's four "Done when" items, plus the QUAN-28 checks
that spectral and Kernighan-Lin actually balance on case30.
Save as tests/test_case30.py. Run from the repo root (no -W ignore: warnings must be surfaced):
    python -m unittest tests.test_case30 -v
"""
import os, subprocess, sys, threading, unittest
import networkx as nx
from baselines.cost import cost
from baselines.heuristics import METHODS, heuristic_split, _build_graph
from grid.loader import load_grid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # tests/ is one level down

BALANCED_METHODS = ("spectral", "kernighan_lin")  # the two that end with balance_pass()
SEEDS = range(5)
BUDGET = 2000
TIMEOUT = 120  # seconds allowed per run
MAX_FACTOR = 2  # "modest factor" for the comparison with random and annealing


def run_with_timeout(fn, timeout):
    """Run fn() in a daemon thread; a hung call fails the test instead of freezing the terminal."""
    out = {}
    def work():
        try:
            out["value"] = fn()
        except BaseException as e:
            out["error"] = e
    t = threading.Thread(target=work, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        raise TimeoutError(f"still running after {timeout}s: something is hung")
    if "error" in out:
        raise out["error"]
    return out["value"]


def load_imbalance(problem, split):
    """The load-imbalance part of cost(): the total minus the cut weight.

    With lam set to 0, cost() returns the cut weight alone, so both numbers come
    from cost() and its formula isn't copied here.
    """
    return cost(problem, split) - cost({**problem, "lam": 0}, split)


class Case30(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p14 = load_grid("case14")
        cls.p30 = load_grid("case30")  # item 1: runs with no errors

    def test_1_same_keys_and_shape_as_case14(self):
        a, b = self.p14, self.p30
        self.assertEqual(set(a), set(b))
        self.assertEqual(b["n_buses"], 30)
        self.assertEqual(len(b["edges"]), len(b["line_weights"]))
        for k in a:  # per-bus arrays in case14 must be per-bus in case30 too
            if hasattr(a[k], "__len__") and len(a[k]) == a["n_buses"]:
                self.assertEqual(len(b[k]), b["n_buses"], f"'{k}' is not per-bus")

    def test_2_all_methods_run_on_case30(self):
        for m in METHODS:
            with self.subTest(method=m):
                run_with_timeout(
                    lambda m=m: heuristic_split(self.p30, method=m, budget=BUDGET, seed=0), TIMEOUT)

    def test_3_fiedler_converges_on_case30_graph(self):
        G = _build_graph(self.p30)
        self.assertTrue(nx.is_connected(G), "case30 graph is disconnected")
        run_with_timeout(lambda: nx.fiedler_vector(G, weight="weight"), 60)

    def test_4_teammate_can_load_case30(self):
        r = subprocess.run([sys.executable, "-c",
                            "from grid.loader import load_grid; load_grid('case30')"],
                           cwd=ROOT, capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr)

    def run_method(self, method, budget, seed):
        return run_with_timeout(
            lambda: heuristic_split(self.p30, method=method, budget=budget, seed=seed), TIMEOUT)

    def test_5_balance_pass_shrinks_imbalance_on_case30(self):
        """QUAN-28: balance_pass() never raises cost() and always lowers the imbalance."""
        for m in BALANCED_METHODS:
            for seed in SEEDS:
                with self.subTest(method=m, seed=seed):
                    # A budget of 0 leaves balance_pass() no flips to try, so this is
                    # the split the method hands to it
                    before = self.run_method(m, budget=0, seed=seed)["split"]
                    after = self.run_method(m, budget=BUDGET, seed=seed)["split"]

                    self.assertLessEqual(cost(self.p30, after), cost(self.p30, before))
                    self.assertLess(load_imbalance(self.p30, after),
                                    load_imbalance(self.p30, before))

    def test_6_balanced_methods_are_competitive_on_case30(self):
        """QUAN-28: case30 has no exact optimum, so compare with random and annealing."""
        for seed in SEEDS:
            costs = {m: cost(self.p30, self.run_method(m, BUDGET, seed)["split"])
                     for m in METHODS}
            limit = MAX_FACTOR * min(costs["random"], costs["annealing"])
            for m in BALANCED_METHODS:
                with self.subTest(method=m, seed=seed):
                    self.assertLessEqual(costs[m], limit)


if __name__ == "__main__":
    unittest.main()
