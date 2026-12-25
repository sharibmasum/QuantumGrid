"""Tests for check_gates() and verdict(), the project's one definition of advantage.

Every test passes in-memory records, so nothing here reads or writes results/.
"""
import pytest

from baselines.benchmark import (
    ACCURACY_EDGE,
    CLASSICAL_METHODS,
    FAIL,
    MANUAL,
    NO_ADVANTAGE,
    NO_DATA,
    NOT_ENOUGH_DATA,
    PASS,
    SPEED_EDGE,
    check_gates,
    verdict,
)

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


def qaoa(n_seeds=5, cost=190.0, depth=1, **fields):
    return [record("qaoa", s, cost, depth=depth, wall_clock_seconds=1.0, **fields)
            for s in range(n_seeds)]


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


# -- every gate needs 5 seeds (PRD §3, NFR-08) --------------------------------

def _warm_sweep(n_seeds):
    return [r for p in range(1, 7) for r in qaoa(n_seeds, depth=p, warm_start=True)]


def _case30_set(n_seeds):
    fields = {"grid": "case30", "exact_cost": None}
    return (classical(n_seeds, **fields) + qaoa(n_seeds, **fields)
            + qaoa(n_seeds, noise=True, **fields))


# For each gate: a function building its result set, and the status 5 seeds earns.
SEED_POWERED_GATES = {
    "P1-1": (classical, PASS),
    "P1-2": (_warm_sweep, PASS),
    "P1-3": (lambda n: classical(n) + qaoa(n), PASS),
    "P2-1": (lambda n: qaoa(5) + qaoa(n, noise=True), PASS),
    "P2-3": (_case30_set, MANUAL),
}


@pytest.mark.parametrize("name", SEED_POWERED_GATES)
def test_four_seeds_is_no_data_and_five_is_enough(name):
    build, expected = SEED_POWERED_GATES[name]
    assert gate(build(4), name)["status"] == NO_DATA
    assert gate(build(5), name)["status"] == expected


def test_one_seed_set_meets_no_gate_and_gives_no_verdict():
    """LC-02's acceptance check: an underpowered set never passes anything."""
    records = classical(1) + qaoa(1, cost=140.0) + qaoa(1, cost=140.0, noise=True)
    for name in SEED_POWERED_GATES:
        assert gate(records, name)["status"] == NO_DATA, name
    assert verdict(records=records)["verdict"] == NOT_ENOUGH_DATA


def test_empty_set_gives_no_verdict():
    assert verdict(records=[])["verdict"] == NOT_ENOUGH_DATA


# -- the verdict (PRD §3) -----------------------------------------------------

def test_verdict_reports_an_accuracy_edge_only_when_qaoa_beats_every_baseline():
    # spectral is the best baseline, at 165
    assert verdict(records=classical() + qaoa(cost=164.0))["verdict"] == ACCURACY_EDGE
    assert verdict(records=classical() + qaoa(cost=166.0))["verdict"] == NO_ADVANTAGE


def test_unfair_baselines_block_an_edge():
    unfair = classical(costs={**FAIR_COSTS, "spectral": 20_000.0}) + qaoa(cost=140.0)
    assert gate(unfair, "P1-1")["status"] == FAIL
    result = verdict(records=unfair)
    assert result["verdict"] == NO_ADVANTAGE
    assert "P1-1" in result["reason"]


def test_baselines_with_a_smaller_budget_than_qaoa_are_not_compared():
    records = classical(budget=100) + qaoa(cost=140.0, budget=200)
    assert verdict(records=records)["verdict"] == NOT_ENOUGH_DATA


def test_only_hardware_time_can_give_a_speed_edge():
    # Equal cost to the best baseline, and ten times faster than any of them
    fast = [{**r, "wall_clock_seconds": 0.001} for r in qaoa(cost=165.0)]
    on_hardware = [{**r, "hardware": True} for r in fast]
    assert verdict(records=classical() + fast)["verdict"] == NO_ADVANTAGE
    assert verdict(records=classical() + on_hardware)["verdict"] == SPEED_EDGE


# -- how results are read (docs/gate-checking.md) -----------------------------

def test_newest_run_of_a_seed_wins():
    def stamped(records, timestamp):
        return [{**r, "timestamp": timestamp} for r in records]

    old = stamped(qaoa(cost=140.0), "2026-12-01T00:00:00Z")
    new = stamped(qaoa(cost=190.0), "2026-12-02T00:00:00Z")
    # Newest last, then newest first: file order must not matter
    assert verdict(records=classical() + old + new)["verdict"] == NO_ADVANTAGE
    assert verdict(records=classical() + new + old)["verdict"] == NO_ADVANTAGE


def test_repeating_one_seed_does_not_count_as_more_seeds():
    repeated = [record("qaoa", 0, 140.0, depth=1) for _ in range(5)]
    assert verdict(records=classical() + repeated)["verdict"] == NOT_ENOUGH_DATA
