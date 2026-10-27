"""
tests/test_qaoa.py

Unit tests for the 5-node QAOA toy MaxCut implementation.
Verifies graph layout, Hamiltonian operator dimensions, and algorithm execution.
"""

from quantum.qaoa import (
    build_toy_5node_graph,
    build_maxcut_pauli_op,
    run_qaoa_toy,
)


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