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
    # Find the number of buses
    n = problem["n_buses"]

    # Start without a best solution
    best_split = None
    best_cost = float("inf")

    # Try every unique two-zone split
    for bits in product([1, -1], repeat=n - 1):
        # Keep bus 0 fixed at +1
        split = [1] + list(bits)

        # Calculate the cost of this split
        current_cost = cost(problem, split)

        # Save it if it is better than the previous best
        if current_cost < best_cost:
            best_cost = current_cost
            best_split = split

    # Return the best split and its cost
    return {
        "split": best_split,
        "cost": best_cost
    }
