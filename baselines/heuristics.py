"""Owned by: Grid and Classical team.

Random sampling, spectral partitioning, Kernighan-Lin, and simulated
annealing, all scored against baselines.cost.cost().
"""

import networkx as nx
import numpy as np

from baselines.cost import cost

METHODS = ("random", "spectral", "kernighan_lin", "annealing")


def _build_graph(problem: dict) -> nx.Graph:
    G = nx.Graph()
    G.add_nodes_from(range(problem["n_buses"]))
    for (i, j), w in zip(problem["edges"], problem["line_weights"]):
        G.add_edge(i, j, weight=w)
    return G


def _random_split(problem: dict, budget: int, seed: int) -> list:
    rng = np.random.default_rng(seed)
    n = problem["n_buses"]

    best_split, best_cost = None, float("inf")
    for _ in range(max(budget, 1)):
        split = [int(rng.choice([1, -1])) for _ in range(n)]
        c = cost(problem, split)
        if c < best_cost:
            best_cost, best_split = c, split
    return best_split


def balance_pass(problem: dict, split: list, max_evals: int) -> list:
    """Improve a split by greedy single-bus flips, scored only by cost().

    A deterministic post-hoc balancing pass for the min-cut heuristics
    (spectral and Kernighan-Lin) that otherwise ignore the load-imbalance
    term. Each round tries flipping every bus, keeps the single best strict
    improvement (lowest bus index on ties), and repeats until no flip helps
    or the evaluation budget runs out.

    Args:
        problem: output of grid.loader.load_grid.
        split: starting split of +1/-1 values; not modified.
        max_evals: cap on cost() calls for trial flips, so the pass can share
            a method's evaluation budget with the other heuristics.

    Returns:
        A new split whose cost is never higher than the starting split's.
    """
    # Work on a copy so the caller's split is left untouched
    split = list(split)
    current = cost(problem, split)
    evals = 0

    while evals < max_evals:
        # Score every single-bus flip and remember the best one
        best_i, best_c = None, current
        for i in range(len(split)):
            if evals >= max_evals:
                break
            split[i] *= -1
            c = cost(problem, split)
            split[i] *= -1
            evals += 1
            if c < best_c:
                best_i, best_c = i, c

        # Stop at a local minimum: no flip lowers the cost
        if best_i is None:
            break

        # Apply the best flip and go again
        split[best_i] *= -1
        current = best_c

    return split


def _fiedler_vector(G: nx.Graph) -> np.ndarray:
    """Return the Fiedler vector of G's weighted Laplacian, one value per bus.

    Uses a dense eigendecomposition rather than nx.fiedler_vector, which
    starts from a random vector. This is exact and deterministic, and cheap
    at the grid sizes we can brute-force against anyway.
    """
    L = nx.laplacian_matrix(G, nodelist=sorted(G.nodes), weight="weight")
    _, vecs = np.linalg.eigh(L.toarray().astype(float))
    return vecs[:, 1]


def _spectral(problem: dict, budget: int) -> list:
    """Balance-aware spectral bisection, scored only by cost().

    1. Sweep cut: order buses by Fiedler value and try each of the n-1
       threshold splits along that order, keeping the cheapest under cost().
       The plain sign split is one of these thresholds. Because cost()
       includes the load-imbalance penalty, the split point is chosen for
       the full objective rather than for min-cut alone.
    2. Spend whatever is left of the evaluation budget on balance_pass().

    Takes no seed: the result depends only on the problem and the budget.
    """
    # Order buses along the Fiedler vector (bus index breaks ties)
    G = _build_graph(problem)
    fiedler = _fiedler_vector(G)
    n = problem["n_buses"]
    order = sorted(range(n), key=lambda i: (fiedler[i], i))

    # Sweep cut: the first k buses in that order form zone -1
    best_split, best_cost = None, float("inf")
    for k in range(1, n):
        split = [1] * n
        for i in order[:k]:
            split[i] = -1
        c = cost(problem, split)
        if c < best_cost:
            best_cost, best_split = c, split

    # Refine with the remaining budget (the sweep used n-1 evaluations)
    return balance_pass(problem, best_split, max_evals=max(budget - (n - 1), 0))


def _kernighan_lin(problem: dict, budget: int, seed: int) -> list:
    """Balance-aware Kernighan-Lin bisection, scored only by cost().

    1. Kernighan-Lin: networkx's seeded bisection into two equal-count halves
       that minimises cut weight. It never looks at bus loads, so on its own
       it can leave a large load imbalance.
    2. Spend the evaluation budget on balance_pass(), which flips single buses
       under cost() and so trades cut weight against the imbalance penalty.

    Kernighan-Lin itself makes no cost() calls, so the whole budget goes to
    the balancing pass.
    """
    # Min-cut, equal-count bisection (seed picks the random starting halves)
    G = _build_graph(problem)
    part_a, _ = nx.algorithms.community.kernighan_lin_bisection(
        G, weight="weight", seed=seed
    )
    split = [1 if i in part_a else -1 for i in range(problem["n_buses"])]

    # Refine for the full objective, including the load-imbalance term
    return balance_pass(problem, split, max_evals=budget)


def _simulated_annealing(problem: dict, budget: int, seed: int) -> tuple:
    rng = np.random.default_rng(seed)

    n = problem["n_buses"]
    split = [int(rng.choice([1, -1])) for _ in range(n)]
    best_split, best_cost = split[:], cost(problem, split)

    T = 1.0
    for _ in range(budget):
        i = rng.integers(n)
        trial = split[:]
        trial[i] *= -1

        dc = cost(problem, trial) - cost(problem, split)
        if dc < 0 or rng.random() < np.exp(-dc / max(T, 1e-6)):
            split = trial
            c = cost(problem, split)
            if c < best_cost:
                best_cost, best_split = c, split[:]
        T *= 0.995

    return best_split, best_cost


def heuristic_split(problem: dict, method: str, budget: int, seed: int) -> dict:
    """Run one classical heuristic and return a result.

    Args:
        problem: output of grid.loader.load_grid.
        method: one of METHODS.
        budget: number of cost evaluations allowed.
        seed: random seed, stored in the result for reproducibility.
    """
    if method == "random":
        split = _random_split(problem, budget, seed)
    elif method == "spectral":
        split = _spectral(problem, budget)
    elif method == "kernighan_lin":
        split = _kernighan_lin(problem, budget, seed)
    elif method == "annealing":
        split, _ = _simulated_annealing(problem, budget, seed)
    else:
        raise ValueError(f"unknown method: {method}")

    return {
        "split": split,
        "cost": cost(problem, split),
        "method": method,
        "seed": seed,
    }
