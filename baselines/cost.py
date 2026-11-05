"""Owned by: Grid and Classical team.

The cost function and the brute-force exact solver. cost() is the only
thing allowed to score a split — every other method's output gets judged
by calling it.
"""

from itertools import product


def cost(problem: dict, split: list) -> float:
    # Check that the split has one value for each bus
    if len(split) != problem["n_buses"]:
        raise ValueError("Split must contain one value per bus")

    # Each bus must belong to either zone +1 or zone -1
    if any(z not in (1, -1) for z in split):
        raise ValueError("Split values must be +1 or -1")

    # Calculate the cost of connections crossing zones
    cut = sum(
        w * (1 - split[i] * split[j]) / 2
        for (i, j), w in zip(
            problem["edges"], problem["line_weights"]
        )
    )

    # Calculate the penalty for unequal zone loads
    balance = problem["lam"] * sum(
        d * z for d, z in zip(problem["bus_loads"], split)
    ) ** 2

    # Return the total cost
    return float(cut + balance)


def exact_best(problem: dict) -> dict:
    """Brute-force every split and return the best one and its cost.

    Only feasible up to ~25 buses.
    """
    raise NotImplementedError
