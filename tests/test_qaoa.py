"""
tests/test_qaoa.py

Unit tests for the 5-node QAOA toy MaxCut implementation.
Verifies graph layout, Hamiltonian operator dimensions, and algorithm execution.
"""

import pytest
from qiskit.quantum_info import Statevector

from grid.loader import load_grid
from quantum.qaoa import (
    build_toy_5node_graph,
    build_maxcut_pauli_op,
    run_qaoa_toy,
    build_grid_cost_operator,
    build_grid_qaoa_circuit,
    _cvar,
    _decode_split,
    _apply_block_assignment,
)


def test_cvar_uses_lowest_cost_counts_and_partial_bucket():
    # 12 shots: the lowest quarter contains two cost-1 shots and one cost-4 shot.
    counts = {"11": 7, "01": 3, "10": 2}
    scores = {"11": 100, "01": 4, "10": 1}
    assert _cvar(counts, scores.__getitem__) == pytest.approx(2.0)
    assert _cvar(counts, scores.__getitem__, alpha=1) == pytest.approx(714 / 12)


def test_cvar_rounds_up_fractional_tail():
    assert _cvar({"0": 1, "1": 4}, {"0": 3, "1": 5}.__getitem__) == 4


def test_measurement_decoding_and_frozen_block_assignment():
    assert _decode_split("011") == [-1, -1, 1]
    original = [1, 1, -1, -1]
    assert _apply_block_assignment(original, [1, 3], "01") == [1, -1, -1, 1]
    assert original == [1, 1, -1, -1]


def test_toy_graph_structure():
    """Confirms the 5-node toy graph has the expected 5 nodes and 6 edges."""
    G = build_toy_5node_graph()
    assert G.number_of_nodes() == 5
    assert G.number_of_edges() == 6


def test_pauli_operator_num_qubits():
    """
    Confirms H_C matches system dimensionality:
    - 5 qubits (1 per graph node)
    - 6 Pauli terms (1 ZZ interaction per graph edge)
    """
    G = build_toy_5node_graph()
    H_C = build_maxcut_pauli_op(G)
    assert H_C.num_qubits == 5
    assert len(H_C) == 6


def test_qaoa_run_end_to_end():
    """
    Runs the full hybrid loop with p=1 layer.
    Ensures the optimizer runs without crashing and achieves near-optimal cut (>= 4).
    """
    res = run_qaoa_toy(p=1, shots=500, seed=42)
    assert "best_bitstring" in res
    assert len(res["best_bitstring"]) == 5
    # The global optimum is 5 edges cut; p=1 reliably finds at least 4 edges cut
    assert res["best_cut"] >= 4


def classical_grid_cost(problem, bits):
    """Evaluates C(z) directly from the formula; bits[i] is the bit of bus i."""
    z = [1 - 2 * b for b in bits]
    cut = sum(
        w * (1 - z[i] * z[j]) / 2
        for (i, j), w in zip(problem["edges"], problem["line_weights"])
    )
    imbalance = sum(d * zi for d, zi in zip(problem["bus_loads"], z))
    return cut + problem["lam"] * imbalance**2


def operator_grid_cost(op, bits):
    """Evaluates <z|H|z> for the basis state where bus i has bit bits[i]."""
    label = "".join(str(b) for b in reversed(bits))
    return Statevector.from_label(label).expectation_value(op).real


@pytest.fixture(scope="module")
def grid_problem():
    return load_grid("case14")


def test_grid_operator_num_qubits(grid_problem):
    """Confirms the grid cost operator spans 14 qubits (1 per bus)."""
    op = build_grid_cost_operator(grid_problem)
    assert op.num_qubits == 14


@pytest.mark.parametrize("depth", [1, 2])
def test_grid_circuit_builds_and_decomposes(grid_problem, depth):
    """Confirms the grid QAOA circuit builds and decomposes at depth 1 and 2."""
    qc = build_grid_qaoa_circuit(grid_problem, depth=depth)
    assert qc.num_qubits == 14
    qc.decompose()


def test_grid_operator_matches_classical_cost(grid_problem):
    """
    Confirms the operator's expectation value on hand-picked bitstrings equals
    the C(z) formula, including an asymmetric bitstring that catches bit-order bugs.
    """
    op = build_grid_cost_operator(grid_problem)
    bitstrings = [
        [0] * 14,
        [1, 0] * 7,
        [0, 0, 1, 1, 0, 1, 0, 1, 1, 0, 0, 1, 0, 1],
        [1] + [0] * 13,
    ]
    for bits in bitstrings:
        assert operator_grid_cost(op, bits) == pytest.approx(
            classical_grid_cost(grid_problem, bits), rel=1e-9
        )
