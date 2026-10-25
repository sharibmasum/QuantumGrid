"""Owned by: Grid and Classical team.

Random sampling, spectral partitioning, Kernighan-Lin, and simulated
annealing, all scored against baselines.cost.cost().
"""

METHODS = ("random", "spectral", "kernighan_lin", "annealing")


def heuristic_split(problem: dict, method: str, budget: int, seed: int) -> dict:
    """Run one classical heuristic and return a result.

    Args:
        problem: output of grid.loader.load_grid.
        method: one of METHODS.
        budget: number of cost evaluations allowed.
        seed: random seed, stored in the result for reproducibility.
    """
    raise NotImplementedError
