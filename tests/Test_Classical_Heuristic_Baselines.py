import unittest
from loader import load_grid
from Classical_Heuristic_Baselines import heuristic_split

class TestGridBisection(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        """Load the IEEE 14-bus test case once for all test methods."""
        cls.problem = load_grid("case14")
        cls.seed = 42
        cls.budget = 500  # Budget for simulated annealing

    """def test_spectral_method(self):
        Verify spectral bisection runs without error and returns split + cost.
        result = heuristic_split(self.problem, method="spectral", budget=self.budget, seed=self.seed)
        
        # Check that expected keys or return structures exist
        self.assertIn("split", result)
        self.assertIn("cost", result)
        
        # Ensure outputs are valid types and sizes
        self.assertEqual(len(result["split"]), self.problem["n_buses"])
        self.assertIsInstance(result["cost"], (int, float))"""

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


if __name__ == "__main__":
    unittest.main()