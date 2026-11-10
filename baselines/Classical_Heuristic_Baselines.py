import networkx as nx
import numpy as np
#from cost import cost


def _build_graph(problem):
    G = nx.Graph()
    G.add_nodes_from(range(problem["n_buses"]))
    for (i, j), w in zip(problem["edges"], problem["line_weights"]):
        G.add_edge(i, j, weight=w)
    return G
def _spectral(problem):
    G = _build_graph(problem)
    fiedler = nx.fiedler_vector(G, weight="weight")
    return [1 if v >= 0 else -1 for v in fiedler]

def _kernighan_lin(problem, seed):
    G = _build_graph(problem)
    part_a, _ = nx.algorithms.community.kernighan_lin_bisection(
        G, weight="weight", seed=seed
    )

    return [1 if i in part_a else -1 for i in range(problem["n_buses"])]
def _simulated_annealing(problem, budget, seed):

    # Produce seed that ensures result is replicable.
    rng = np.random.default_rng(seed)

    # Find number of vertices in the graph (buses) then partition the graph into two sets. Namely, -1 and +1.
    n = problem["n_buses"]
    split = [rng.choice([1, -1]) for _ in range(n)]

    # Compute the cost of current partition using hamiltonion method. Set best split as our current partition.
    best_split, best_cost = split[:], cost(problem, split)

    # Initialize temperature for annealing algorihtm.
    T = 1.0

    # Employ annealing algorithm iteratively.
    for step in range(budget):

        # Simulate a "guess" by choosing a random index in our partition. Set trial to be our current partition.
        i = rng.integers(n)
        trial = split[:]

        # Flip the vertex at the indicated index into the opposite set of our partition. Then compare the cost of our new partition to that of the old.
        trial[i] *= -1
        dc = cost(problem, trial) - cost(problem, split)

        # If the new partition is lower cost then let split be overwritten by the new partion. If the cost is HIGHER but the temperature is also relatively high, do the same.
        # If neither of the above are true, reject the new partition and lower the temperature for the next iteration.
        if dc < 0 or rng.random() < np.exp(-dc / max(T, 1e-6)):
            split = trial
            c = cost(problem, split)

            # If the cost of our trial was stricly less than our original partition, set best cost to reflect this value.
            if c < best_cost:
                best_cost, best_split = c, split[:]
        T *= 0.995
    return best_split, best_cost

def cost():
    return 0

def heuristic_split(problem, method, budget, seed):

    # Spectral and Kernighan are budget independent; that is, neither utilize the budget parameter as it's solely intended for Annealing.
    if method == "spectral":
        split = _spectral(problem)
    elif method == "kernighan_lin":
        split = _kernighan_lin(problem, seed)
    elif method == "annealing":
        split, _ = _simulated_annealing(problem, budget, seed)
    else:
        raise ValueError(f"unknown method: {method}")
    return {"split": split, "cost": cost(problem, split), "method": method}