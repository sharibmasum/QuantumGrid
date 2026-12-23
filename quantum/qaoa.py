"""Owned by: Quantum team.

Builds the cost operator from baselines.cost.cost(), runs QAOA on a
Qiskit simulator, and returns the lowest-cost split seen.

Before trusting any QAOA number: the cost operator must agree with
baselines.cost.cost() on every split of the 14-bus grid (16,384 of them).
"""
from math import ceil
from typing import Callable, Dict, List, Tuple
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

# --- Case30 support (KT-02) -------------------------------------------------
# A monolithic circuit needs one qubit per bus. A 30-qubit statevector is 16 GB
# (complex128), and an MPS simulator does not help much here because the
# load-balance term couples every pair of loaded buses. So above this many
# buses qaoa_split switches to the qubit-bounded sequential approach below.
MAX_MONOLITHIC_QUBITS = 20
DEFAULT_BLOCK_QUBITS = 10   # qubits per sub-circuit (well inside the validated 14)
DEFAULT_SWEEPS = 2          # passes over all blocks
CVAR_ALPHA = 0.25
CVAR_SHOTS_PER_ITERATION = 1000


def _validate_objective(objective: str) -> None:
    if objective not in ("mean", "cvar"):
        raise ValueError("objective must be 'mean' or 'cvar'")


def _decode_split(bitstring: str) -> List[int]:
    """Convert Qiskit's little-endian measurements to bus order."""
    return [1 if b == "0" else -1 for b in reversed(bitstring)]


def _cvar(counts: Dict[str, int], score: Callable[[str], float],
          alpha: float = CVAR_ALPHA) -> float:
    """Average the lowest ceil(alpha * shots) sampled costs, counting repetitions.

    See Barkoutsos et al., Improving Variational Quantum Optimization using
    CVaR, Quantum 4, 256 (2020), https://doi.org/10.22331/q-2020-04-20-256.
    For minimization the tail contains the best (lowest-cost) samples.
    """
    tail_size = ceil(alpha * sum(counts.values()))
    remaining = tail_size
    total = 0.0
    for value, count in sorted((score(bits), count) for bits, count in counts.items()):
        used = min(count, remaining)
        total += used * value
        remaining -= used
        if remaining == 0:
            break
    return total / tail_size


def _run_qaoa(
    cost_op: SparsePauliOp, depth: int, budget: int, seed: int, noisy: bool,
    initial_params: "list[float] | np.ndarray | None" = None,
    objective: str = "mean",
    *, score: Callable[[str], float] | None = None,
):
    """Optimize QAOA parameters for `cost_op`, then sample the optimized circuit.

    Returns (counts, optimal_energy, optimal_params, optimizer_shots). Shared
    by the monolithic and sequential paths. CVaR uses the supplied classical
    bitstring scorer, which must evaluate the full split using cost().

    initial_params (OI-02): optional angles in circuit parameter order (beta,
    then gamma) to seed COBYLA from, instead of a random x0.
    """
    _validate_objective(objective)
    circuit = QAOAAnsatz(cost_operator=cost_op, reps=depth)
    # Both optimization paths are noiseless; noisy=True affects final sampling
    # only, just as it did before CVaR was introduced.
    if objective == "mean":
        estimator = StatevectorEstimator()

        def cost_func(params):
            energy = estimator.run(
                [(circuit, cost_op, params)]
            ).result()[0].data.evs
            return float(energy)
    else:
        if score is None:
            raise ValueError("cvar requires a bitstring cost scorer")
        sampler = StatevectorSampler(default_shots=CVAR_SHOTS_PER_ITERATION, seed=seed)
        measured = circuit.copy()
        measured.measure_all()

        def cost_func(params):
            bound = measured.assign_parameters(params)
            counts = sampler.run([bound]).result()[0].data.meas.get_counts()
            return _cvar(counts, score)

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
        compiled = transpile(bound, backend=backend, seed_transpiler=seed)
        counts = backend.run(compiled, shots=budget, seed_simulator=seed).result().get_counts()
    else:
        sampler = StatevectorSampler(default_shots=budget, seed=seed)
        counts = sampler.run([bound]).result()[0].data.meas.get_counts()

    optimizer_shots = result.nfev * CVAR_SHOTS_PER_ITERATION if objective == "cvar" else 0
    return counts, float(result.fun), result.x.tolist(), int(optimizer_shots)


def qaoa_split(
    problem: dict, depth: int, budget: int, seed: int, noisy: bool = False,
    *, initial_params: "list[float] | np.ndarray | None" = None,
    objective: str = "mean",
) -> dict:
    """Run QAOA on a simulator and return a result.

    Grids with more than MAX_MONOLITHIC_QUBITS buses (case30) are routed to
    qaoa_split_sequential, which keeps every circuit small.

    Args:
        problem: output of grid.loader.load_grid.
        depth: number of QAOA layers (p).
        budget: number of final sampling shots (excludes CVaR optimizer shots).
        seed: random seed, stored in the result for reproducibility.
        noisy: routes sampling through a qiskit_aer.AerSimulator
            configured with a basic depolarizing + readout noise model
            instead of StatevectorSampler.
        initial_params: optional angles in circuit parameter order (beta, then
            gamma). Only applies to the monolithic path: case30's sequential
            path re-partitions buses into fresh random blocks on every call,
            so there is no stable parameter shape to warm-start from.
        objective: "mean" for exact mean energy, or "cvar" for the lowest-cost
            CVAR_ALPHA fraction of CVAR_SHOTS_PER_ITERATION noiseless samples.
    """
    _validate_objective(objective)
    if problem["n_buses"] > MAX_MONOLITHIC_QUBITS:
        return qaoa_split_sequential(problem, depth, budget, seed, noisy=noisy,
                                     objective=objective)

    cost_op = build_grid_cost_operator(problem)
    counts, energy, optimal_params, optimizer_shots = _run_qaoa(
        cost_op, depth, budget, seed, noisy, initial_params,
        objective=objective, score=lambda bits: cost(problem, _decode_split(bits)),
    )

    # Select the lowest-cost split, scored by baselines.cost.cost — the
    # one function every split's quality is judged by.
    best_split, best_cost = None, float("inf")

    for bitstring in counts:
        z = _decode_split(bitstring)
        c = cost(problem, z)

        if c < best_cost:
            best_cost = c
            best_split = z

    return {
        "split": best_split,
        "cost": best_cost,
        "depth": depth,
        "budget": budget,
        "objective": objective,
        "cvar_alpha": CVAR_ALPHA if objective == "cvar" else None,
        "optimizer_shots_per_iteration": CVAR_SHOTS_PER_ITERATION if objective == "cvar" else 0,
        "optimizer_shots": optimizer_shots,
        "seed": seed,
        "optimal_energy": energy,
        "optimal_params": optimal_params,
        "noise": noisy,
        "mode": "monolithic",
    }


def build_block_cost_operator(problem: dict, block: List[int], split: List[int]) -> SparsePauliOp:
    """Cost operator over the buses in `block`, with every other bus frozen at `split`.

    Qubit k stands for bus block[k]. Constants are kept, so the operator's
    diagonal entry for a block assignment equals baselines.cost.cost() of the
    full split with that assignment dropped in. That makes sub-problem energies
    directly comparable to the global cost, and is what the tests check.
    """
    nb = len(block)
    qubit = {bus: k for k, bus in enumerate(block)}
    d = problem["bus_loads"]
    lam = problem["lam"]

    const = 0.0
    z_coeff = np.zeros(nb)                 # coefficient on Z_k
    zz_coeff: Dict[Tuple[int, int], float] = {}   # coefficient on Z_k Z_l, k < l

    # Cut term: w * (1 - s_i s_j) / 2 for every line.
    for (i, j), w in zip(problem["edges"], problem["line_weights"]):
        const += w / 2
        in_i, in_j = i in qubit, j in qubit
        if in_i and in_j:
            k, l = sorted((qubit[i], qubit[j]))
            zz_coeff[(k, l)] = zz_coeff.get((k, l), 0.0) - w / 2
        elif in_i:
            z_coeff[qubit[i]] -= w / 2 * split[j]
        elif in_j:
            z_coeff[qubit[j]] -= w / 2 * split[i]
        else:
            const -= w / 2 * split[i] * split[j]

    # Balance term: lam * (L_fixed + sum_k d_k Z_k)^2, expanded (Z_k^2 = 1).
    fixed_load = sum(d[b] * split[b] for b in range(problem["n_buses"]) if b not in qubit)
    const += lam * fixed_load ** 2 + lam * sum(d[b] ** 2 for b in block)
    for k, bus in enumerate(block):
        z_coeff[k] += 2 * lam * fixed_load * d[bus]
    for k in range(nb):
        for l in range(k + 1, nb):
            zz_coeff[(k, l)] = zz_coeff.get((k, l), 0.0) + 2 * lam * d[block[k]] * d[block[l]]

    terms: List[Tuple[str, float]] = [("I" * nb, const)]
    terms += [(_z_label(nb, k), c) for k, c in enumerate(z_coeff)]
    terms += [(_z_label(nb, k, l), c) for (k, l), c in zz_coeff.items()]
    return SparsePauliOp.from_list(terms).simplify()


def _block_size(n: int, block_qubits: int) -> int:
    """Near-equal block size so that no block exceeds `block_qubits`."""
    n_blocks = -(-n // block_qubits)     # ceil
    return -(-n // n_blocks)


def _regional_blocks(problem: dict, block_qubits: int, rng) -> List[List[int]]:
    """Cut the buses into near-equal blocks of at most `block_qubits`.

    Blocks follow a breadth-first walk of the grid from a random bus, so each
    block is a connected region (the regional sub-problems SPLIT-Q solves).
    """
    n = problem["n_buses"]
    G = nx.Graph()
    G.add_nodes_from(range(n))
    G.add_edges_from(problem["edges"])

    start = int(rng.integers(n))
    order = [start] + [v for _, v in nx.bfs_edges(G, start)]
    order += [v for v in range(n) if v not in order]   # buses not reachable from start

    size = _block_size(n, block_qubits)
    return [order[k:k + size] for k in range(0, n, size)]


def _apply_block_assignment(split: List[int], block: List[int], bitstring: str) -> List[int]:
    """Decode a block measurement into a full split with other buses frozen."""
    trial = split[:]
    for bus, z in zip(block, _decode_split(bitstring)):
        trial[bus] = z
    return trial


def qaoa_split_sequential(
    problem: dict,
    depth: int,
    budget: int,
    seed: int,
    noisy: bool = False,
    block_qubits: int = DEFAULT_BLOCK_QUBITS,
    sweeps: int = DEFAULT_SWEEPS,
    objective: str = "mean",
) -> dict:
    """Qubit-bounded sequential QAOA, in the spirit of SPLIT-Q (PRD 5.4).

    Starts from a seeded random split. Each step picks a regional block of at
    most `block_qubits` buses, freezes every other bus, builds the block's cost
    operator, and runs ordinary QAOA on just those qubits. The best sampled
    block assignment (scored by baselines.cost.cost on the full split) replaces
    the incumbent only if it lowers the cost. Every circuit has at most
    `block_qubits` qubits, whatever the grid size.

    `budget` is the final sampling budget, split evenly over all sub-problems.
    CVaR adds noiseless optimizer shots on every block, recorded separately.
    `optimal_energy` is the last sub-problem's objective (mean energy or CVaR)
    in global cost units, with all other buses frozen.
    """
    _validate_objective(objective)
    rng = np.random.default_rng(seed)
    n = problem["n_buses"]

    split = [int(rng.choice([1, -1])) for _ in range(n)]
    best_cost = cost(problem, split)

    blocks_per_sweep = -(-n // _block_size(n, block_qubits))
    shots = max(budget // (blocks_per_sweep * sweeps), 1)

    energy = float("nan")
    n_subproblems = 0
    optimizer_shots = 0
    for _ in range(sweeps):
        for block in _regional_blocks(problem, block_qubits, rng):
            block_op = build_block_cost_operator(problem, block, split)
            sub_seed = int(rng.integers(2**31 - 1))
            counts, energy, _, block_optimizer_shots = _run_qaoa(
                block_op, depth, shots, sub_seed, noisy, objective=objective,
                score=lambda bits: cost(problem, _apply_block_assignment(split, block, bits)),
            )
            optimizer_shots += block_optimizer_shots
            n_subproblems += 1

            base, improved = split, None
            for bitstring in counts:
                trial = _apply_block_assignment(base, block, bitstring)
                c = cost(problem, trial)
                if c < best_cost:
                    best_cost, improved = c, trial
            if improved is not None:
                split = improved

    return {
        "split": split,
        "cost": best_cost,
        "depth": depth,
        "budget": budget,
        "objective": objective,
        "cvar_alpha": CVAR_ALPHA if objective == "cvar" else None,
        "optimizer_shots_per_iteration": CVAR_SHOTS_PER_ITERATION if objective == "cvar" else 0,
        "optimizer_shots": optimizer_shots,
        "seed": seed,
        "optimal_energy": energy,
        "noise": noisy,
        "mode": "sequential",
        "block_qubits": block_qubits,
        "sweeps": sweeps,
        "n_subproblems": n_subproblems,
    }
