"""Tests for check_gates() and verdict(), the project's one definition of advantage.

Every test passes in-memory records, so nothing here reads or writes results/.
"""
from baselines.benchmark import CLASSICAL_METHODS, FAIL, NO_DATA, PASS, check_gates

EXACT = 134.04
FAIR_COSTS = {"random": 190.0, "spectral": 165.0, "kernighan_lin": 200.0, "annealing": 200.0}


def record(method, seed, cost, **fields):
    """One result in the shape save_result() writes."""
    return {
        "method": method, "grid": "case14", "seed": seed, "depth": None, "budget": 200,
        "noise": False, "warm_start": False, "hardware": False,
        "cost": cost, "exact_cost": EXACT, "wall_clock_seconds": 0.01, **fields,
    }


def classical(n_seeds=5, costs=FAIR_COSTS, **fields):
    return [record(m, s, costs[m], **fields)
            for m in CLASSICAL_METHODS for s in range(n_seeds)]


def gate(records, name):
    return next(g for g in check_gates(records=records) if g["gate"] == name)


def test_one_seed_outlier_does_not_flip_p1_1():
    """QUAN-53: a stray 1-seed run about 149x off the optimum changes nothing."""
    fair = classical()
    stray = record("random", 99, 20_000.0, budget=3)
    assert gate(fair, "P1-1")["status"] == PASS
    assert gate(fair + [stray], "P1-1") == gate(fair, "P1-1")


def test_p1_1_still_fails_on_a_five_seed_outlier():
    unfair = classical(costs={**FAIR_COSTS, "spectral": 20_000.0})
    result = gate(unfair, "P1-1")
    assert result["status"] == FAIL
    assert "spectral" in result["detail"]


def test_p1_1_needs_five_seeds_for_every_classical_method():
    four_random = [r for r in classical() if not (r["method"] == "random" and r["seed"] == 4)]
    result = gate(four_random, "P1-1")
    assert result["status"] == NO_DATA
    assert "random" in result["detail"] and ">= 5 seeds" in result["detail"]
