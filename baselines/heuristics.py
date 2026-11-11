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


def _spectral(problem: dict) -> list:
    G = _build_graph(problem)
    fiedler = nx.fiedler_vector(G, weight="weight")
    return [1 if v >= 0 else -1 for v in fiedler]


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
        split = _spectral(problem)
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
