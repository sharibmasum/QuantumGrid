"""Owned by: Quantum team.

Builds the cost operator from baselines.cost.cost(), runs QAOA on a
Qiskit simulator, and returns the lowest-cost split seen.

Before trusting any QAOA number: the cost operator must agree with
baselines.cost.cost() on every split of the 14-bus grid (16,384 of them).
"""
from typing import Dict, List, Tuple
import numpy as np
import networkx as nx
from scipy.optimize import minimize
from qiskit.circuit.library import QAOAAnsatz
from qiskit.primitives import StatevectorEstimator, StatevectorSampler
from qiskit.quantum_info import SparsePauliOp
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, depolarizing_error, ReadoutError
from qiskit import transpile

from baselines.cost import cost

def build_toy_5node_graph() -> nx.Graph:
    """Builds the 5-node butterfly/house graph from IBM's QAOA tutorial."""
    G = nx.Graph()
    G.add_nodes_from(range(5))
    edges = [(0, 1), (0, 2), (1, 2), (1, 3), (2, 4), (3, 4)]
    G.add_edges_from(edges)
    return G

def build_maxcut_pauli_op(G: nx.Graph) -> SparsePauliOp:
  """Constructs the cost Hamiltonian H_C for MaxCut as a SparsePauliOp."""
  n_qubits = G.number_of_nodes()
  pauli_list: List[Tuple[str, float]] = []

  for u, v in G.edges():
    chars = ["I"] * n_qubits
    chars[n_qubits - 1 - u] = "Z"
    chars[n_qubits - 1 - v] = "Z"
    pauli_str = "".join(chars)
    pauli_list.append((pauli_str, 0.5))

  return SparsePauliOp.from_list(pauli_list)

def compute_maxcut_value(x: str, G: nx.Graph) -> int:
    """Calculates the number of separated edges for a given binary partition bitstring.
    Bitstring index i corresponds directly to graph node i.
    """
    cut_count = 0
    for u, v in G.edges():
        if x[u] != x[v]:
            cut_count += 1
    return cut_count

def run_qaoa_toy(p: int = 1, shots: int = 1000, seed: int = 42) -> Dict[str, any]:
    """
    Executes the hybrid quantum-classical optimization loop on the 5-node graph.
    """
    np.random.seed(seed)
    G = build_toy_5node_graph()
    H_C = build_maxcut_pauli_op(G)

    # 1. Measurement-free ansatz for StatevectorEstimator
    ansatz = QAOAAnsatz(cost_operator=H_C, reps=p)

    estimator = StatevectorEstimator(default_precision=1e-6)
    sampler = StatevectorSampler(default_shots=shots, seed=seed)

    # 2. Objective function evaluated by classical optimizer (COBYLA)
    def cost_func(params: np.ndarray) -> float:
        pub = (ansatz, H_C, params)
        job = estimator.run([pub])
        energy = job.result()[0].data.evs
        return float(energy)

    init_params = np.random.uniform(0, np.pi, 2 * p)

    opt_result = minimize(
        cost_func,
        init_params,
        method="COBYLA",
        options={"maxiter": 100, "disp": False}
    )

    # 3. Add measurements ONLY to the circuit passed to the Sampler
    meas_circuit = ansatz.copy()
    meas_circuit.measure_all()

    pub = (meas_circuit, opt_result.x)
    job = sampler.run([pub])
    counts = job.result()[0].data.meas.get_counts()

    best_bitstring = None
    best_cut = -1

    for raw_bs in counts.keys():
        node_bs = raw_bs[::-1]  # Reverse endianness to align with node order
        cut = compute_maxcut_value(node_bs, G)
        if cut > best_cut:
            best_cut = cut
            best_bitstring = node_bs

    return {
        "optimal_params": opt_result.x.tolist(),
        "optimal_energy": float(opt_result.fun),
        "best_bitstring": best_bitstring,
        "best_cut": best_cut,
        "counts": counts,
    }

def _z_label(n_qubits: int, *qubits: int) -> str:
    chars = ["I"] * n_qubits
    for q in qubits:
        chars[n_qubits - 1 - q] = "Z"
    return "".join(chars)

def build_grid_cost_operator(problem: dict) -> SparsePauliOp:
    n = problem["n_buses"]
    d = problem["bus_loads"]
    lam = problem["lam"]
    terms: List[Tuple[str, float]] = []

    for (i, j), w in zip(problem["edges"], problem["line_weights"]):
        terms.append(("I" * n, w / 2))
        terms.append((_z_label(n, i, j), -w / 2))

    terms.append(("I" * n, lam * sum(di * di for di in d)))
    for i in range(n):
        for j in range(i + 1, n):
            terms.append((_z_label(n, i, j), 2 * lam * d[i] * d[j]))

    return SparsePauliOp.from_list(terms).simplify()

def build_grid_qaoa_circuit(problem: dict, depth: int = 1) -> QAOAAnsatz:
    cost_op = build_grid_cost_operator(problem)
    return QAOAAnsatz(cost_operator=cost_op, reps=depth)

def _toy_noise_model(depth: int) -> NoiseModel:
    nm = NoiseModel()
    err_1q = depolarizing_error(0.001 * depth, 1)
    err_2q = depolarizing_error(0.01 * depth, 2)
    nm.add_all_qubit_quantum_error(err_1q, ["rz", "rx", "h"])
    nm.add_all_qubit_quantum_error(err_2q, ["cx"])
    nm.add_all_qubit_readout_error(ReadoutError([[0.98, 0.02], [0.02, 0.98]]))
    return nm

def qaoa_split(
    problem: dict, depth: int, budget: int, seed: int, noisy: bool = False,
    *, initial_params: list[float] | np.ndarray | None = None,
) -> dict:
    """Run QAOA on a simulator and return a result.

    Args:
        problem: output of grid.loader.load_grid.
        depth: number of QAOA layers (p).
        budget: number of circuit shots.
        seed: random seed, stored in the result for reproducibility.
        noisy: routes sampling through a qiskit_aer.AerSimulator 
            configured with a basic depolarizing + readout noise model 
            instead of StatevectorSampler.
        initial_params: optional angles in circuit parameter order (beta, then gamma).
    """
    circuit = build_grid_qaoa_circuit(problem, depth)
    cost_op = build_grid_cost_operator(problem)

    estimator = StatevectorEstimator()
    sampler = StatevectorSampler(default_shots=budget, seed=seed)

    # Objective function for COBYLA
    def cost_func(params):
        energy = estimator.run(
            [(circuit, cost_op, params)]
        ).result()[0].data.evs

        return float(energy)

    if initial_params is None:
        rng = np.random.default_rng(seed)
        x0 = rng.uniform(0, np.pi, circuit.num_parameters)
    else:
        x0 = np.asarray(initial_params, dtype=float)
        if x0.shape != (circuit.num_parameters,) or not np.isfinite(x0).all():
            raise ValueError(f"initial_params must contain {circuit.num_parameters} finite angles")

    # Optimize parameters
    result = minimize(
        cost_func,
        x0,
        method="COBYLA",
        options={"maxiter": 100}
    )

    # Bind optimized parameters and measure
    bound = circuit.assign_parameters(result.x)
    bound.measure_all()

    if noisy:
        backend = AerSimulator(noise_model=_toy_noise_model(depth))
        # Decompose the high-level QAOA instruction into gates Aer supports
        compiled = transpile(bound,backend=backend,seed_transpiler=seed)
        counts = backend.run(compiled, shots=budget,seed_simulator=seed).result().get_counts()
    else:
        sampler = StatevectorSampler(default_shots=budget, seed=seed)
        counts = sampler.run([bound]).result()[0].data.meas.get_counts()

    # Select the lowest-cost split, scored by baselines.cost.cost — the
    # one function every split's quality is judged by.
    best_split, best_cost = None, float("inf")

    for bitstring in counts:
        z = [1 if b == "0" else -1 for b in reversed(bitstring)]
        c = cost(problem, z)

        if c < best_cost:
            best_cost = c
            best_split = z

    return {
        "split": best_split,
        "cost": best_cost,
        "depth": depth,
        "budget": budget,
        "seed": seed,
        "optimal_energy": float(result.fun),
        "optimal_params": result.x.tolist(),
    }
