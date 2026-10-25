"""Owned by: Quantum team.

Builds the cost operator from baselines.cost.cost(), runs QAOA on a
Qiskit simulator, and returns the lowest-cost split seen.

Before trusting any QAOA number: the cost operator must agree with
baselines.cost.cost() on every split of the 14-bus grid (16,384 of them).
"""


def qaoa_split(problem: dict, depth: int, budget: int, seed: int) -> dict:
    """Run QAOA on a simulator and return a result.

    Args:
        problem: output of grid.loader.load_grid.
        depth: number of QAOA layers (p).
        budget: number of circuit shots.
        seed: random seed, stored in the result for reproducibility.
    """
    raise NotImplementedError
