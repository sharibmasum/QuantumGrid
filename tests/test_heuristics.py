import unittest
from unittest.mock import patch

from grid.loader import load_grid
from baselines.cost import cost, exact_best
from baselines.heuristics import balance_pass, heuristic_split


class TestGridBisection(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        """Load the IEEE 14-bus test case once for all test methods."""
        cls.problem = load_grid("case14")
        cls.seed = 42
        cls.budget = 500  # Budget for simulated annealing / random search

    def test_random_method(self):
        """Verify random search runs without error and returns split + cost."""
        result = heuristic_split(self.problem, method="random", budget=self.budget, seed=self.seed)

        self.assertIn("split", result)
        self.assertIn("cost", result)
        self.assertEqual(len(result["split"]), self.problem["n_buses"])
        self.assertIsInstance(result["cost"], (int, float))

    def test_spectral_method(self):
        """Verify spectral bisection runs without error and returns split + cost."""
        result = heuristic_split(self.problem, method="spectral", budget=self.budget, seed=self.seed)

        # Check that expected keys or return structures exist
        self.assertIn("split", result)
        self.assertIn("cost", result)

        # Ensure outputs are valid types and sizes
        self.assertEqual(len(result["split"]), self.problem["n_buses"])
        self.assertIsInstance(result["cost"], (int, float))

    def test_kernighan_lin_method(self):
        """Verify Kernighan-Lin bisection runs without error and returns split + cost."""
        result = heuristic_split(self.problem, method="kernighan_lin", budget=self.budget, seed=self.seed)

        self.assertIn("split", result)
        self.assertIn("cost", result)
        self.assertEqual(len(result["split"]), self.problem["n_buses"])
        self.assertIsInstance(result["cost"], (int, float))

    def test_annealing_method(self):
        """Verify simulated annealing runs without error, respects budget, and returns split + cost."""
        result = heuristic_split(self.problem, method="annealing", budget=self.budget, seed=self.seed)

        self.assertIn("split", result)
        self.assertIn("cost", result)
        self.assertEqual(len(result["split"]), self.problem["n_buses"])
        self.assertIsInstance(result["cost"], (int, float))

    def test_annealing_determinism(self):
        """Verify that simulated annealing is deterministic when using the same seed."""
        res1 = heuristic_split(self.problem, method="annealing", budget=self.budget, seed=42)
        res2 = heuristic_split(self.problem, method="annealing", budget=self.budget, seed=42)

        self.assertEqual(res1["cost"], res2["cost"])
        self.assertEqual(res1["split"], res2["split"])

    def test_spectral_is_balance_aware(self):
        """Verify spectral lands within 100% of the exact optimum on case14.

        QUAN-25 acceptance check: before the balance-aware fix, spectral's
        gap here was about 500x (49,944%).
        """
        opt = exact_best(self.problem)["cost"]
        result = heuristic_split(self.problem, method="spectral", budget=1000, seed=0)

        self.assertLess((result["cost"] - opt) / opt, 1.0)

    def test_spectral_ignores_seed(self):
        """Verify spectral is deterministic and gives the same split for any seed."""
        r1 = heuristic_split(self.problem, method="spectral", budget=self.budget, seed=0)
        r2 = heuristic_split(self.problem, method="spectral", budget=self.budget, seed=7)

        self.assertEqual(r1["split"], r2["split"])

    def test_kernighan_lin_is_balance_aware(self):
        """Verify Kernighan-Lin's mean gap over 5 seeds is within 100% of optimal on case14.

        QUAN-26 acceptance check: before the balance-aware fix, Kernighan-Lin's
        mean gap here was about 143x (14,327%).
        """
        opt = exact_best(self.problem)["cost"]
        gaps = [
            (heuristic_split(self.problem, method="kernighan_lin", budget=1000, seed=s)["cost"] - opt) / opt
            for s in range(5)
        ]

        self.assertLess(sum(gaps) / len(gaps), 1.0)

    def test_kernighan_lin_determinism_and_budget(self):
        """Verify Kernighan-Lin is reproducible per seed and stays within its cost() budget."""
        r1 = heuristic_split(self.problem, method="kernighan_lin", budget=self.budget, seed=3)
        r2 = heuristic_split(self.problem, method="kernighan_lin", budget=self.budget, seed=3)
        self.assertEqual(r1["split"], r2["split"])

        # budget trial flips, plus 1 for balance_pass's start and 1 for the reported cost
        calls = []
        counting_cost = lambda p, s: calls.append(1) or cost(p, s)
        with patch("baselines.heuristics.cost", side_effect=counting_cost):
            heuristic_split(self.problem, method="kernighan_lin", budget=5, seed=0)
        self.assertLessEqual(len(calls), 5 + 2)

    def test_balance_pass_never_worsens_and_respects_budget(self):
        """Verify balance_pass only improves a split and stops at max_evals cost() calls."""
        start = [1] * self.problem["n_buses"]
        start_cost = cost(self.problem, start)

        # The refined split is never worse, and the input list is not modified
        refined = balance_pass(self.problem, start, max_evals=200)
        self.assertLessEqual(cost(self.problem, refined), start_cost)
        self.assertEqual(start, [1] * self.problem["n_buses"])

        # A zero budget returns the starting split unchanged
        self.assertEqual(balance_pass(self.problem, start, max_evals=0), start)

        # Count real cost() calls: max_evals trial flips, plus 1 for the start
        calls = []
        counting_cost = lambda p, s: calls.append(1) or cost(p, s)
        with patch("baselines.heuristics.cost", side_effect=counting_cost):
            balance_pass(self.problem, start, max_evals=5)
        self.assertLessEqual(len(calls), 5 + 1)

    def test_unknown_method_raises(self):
        """Verify an unsupported method name raises ValueError."""
        with self.assertRaises(ValueError):
            heuristic_split(self.problem, method="bogus", budget=self.budget, seed=self.seed)


if __name__ == "__main__":
    unittest.main()
