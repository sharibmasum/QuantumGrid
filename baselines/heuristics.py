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
    """Deterministic post-hoc balancing pass, shared by min-cut heuristics.

    Steepest-descent single-bus flips: each round scores every one-bus flip
    with cost() and applies the best strict improvement (lowest bus index on
    ties). Stops at a local minimum or once max_evals cost() calls are spent,
    so it can share a method's evaluation budget with the other heuristics.
    Never returns a split that costs more than the one it was given.
    """
    split = list(split)
    current = cost(problem, split)
    evals = 0

    while evals < max_evals:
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
        if best_i is None:
            break
        split[best_i] *= -1
        current = best_c

    return split


def _fiedler_vector(G: nx.Graph) -> np.ndarray:
    # Dense eigendecomposition: exact and deterministic (no random start
    # vector, unlike nx.fiedler_vector), and cheap at grid sizes we can
    # brute-force against anyway.
    L = nx.laplacian_matrix(G, nodelist=sorted(G.nodes), weight="weight")
    _, vecs = np.linalg.eigh(L.toarray().astype(float))
    return vecs[:, 1]


def _spectral(problem: dict, budget: int) -> list:
    """Balance-aware spectral bisection, scored only by cost().

    1. Sweep cut: order buses by Fiedler value and try each of the n-1
       threshold splits along that order, keeping the cheapest under cost().
       (The plain sign split is one of these thresholds.) Because the sweep
       scores both cut and load imbalance, the split point is chosen for the
       full objective instead of min-cut alone.
    2. Spend whatever is left of the evaluation budget on balance_pass().

    No seed: the result depends only on the problem and the budget.
    """
    G = _build_graph(problem)
    fiedler = _fiedler_vector(G)
    n = problem["n_buses"]
    order = sorted(range(n), key=lambda i: (fiedler[i], i))

    best_split, best_cost = None, float("inf")
    for k in range(1, n):
        split = [1] * n
        for i in order[:k]:
            split[i] = -1
        c = cost(problem, split)
        if c < best_cost:
            best_cost, best_split = c, split

    return balance_pass(problem, best_split, max_evals=max(budget - (n - 1), 0))


def _kernighan_lin(problem: dict, seed: int) -> list:
    G = _build_graph(problem)
    part_a, _ = nx.algorithms.community.kernighan_lin_bisection(
        G, weight="weight", seed=seed
    )
    return [1 if i in part_a else -1 for i in range(problem["n_buses"])]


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
        split = _kernighan_lin(problem, seed)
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
