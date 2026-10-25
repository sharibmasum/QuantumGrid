"""Owned by: Grid and Classical team.

The cost function and the brute-force exact solver. cost() is the only
thing allowed to score a split — every other method's output gets judged
by calling it.
"""


def cost(problem: dict, split: list) -> float:
    """Return C(z) for one split of the grid.

    Args:
        problem: output of grid.loader.load_grid.
        split: list of +1/-1, one per bus.
    """
    raise NotImplementedError


def exact_best(problem: dict) -> dict:
    """Brute-force every split and return the best one and its cost.

    Only feasible up to ~25 buses.
    """
    raise NotImplementedError
