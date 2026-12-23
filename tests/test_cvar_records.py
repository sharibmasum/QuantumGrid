"""QUAN-31: objective selection, persistence, and gate isolation."""
import json

from baselines.benchmark import (
    CLASSICAL_METHODS, NO_DATA, NOT_ENOUGH_DATA, PASS,
    check_gates, normalize_record, summarize_results, verdict,
)
from scripts import run_experiment


def _record(seed, **overrides):
    return {
        "method": "qaoa", "grid": "case14", "seed": seed, "depth": 1,
        "budget": 1000, "cost": 120.0, "exact_cost": 100.0,
        "wall_clock_seconds": 1.0, **overrides,
    }


def test_objectives_are_separate_configurations():
    records = [_record(seed) for seed in range(3)]
    records += [_record(seed, objective="cvar", cost=110) for seed in range(3)]
    rows = summarize_results([normalize_record(r) for r in records])
    by_objective = {row["objective"]: row for row in rows}
    assert set(by_objective) == {"mean", "cvar"}
    assert by_objective["mean"]["mean_cost"] == 120
    assert by_objective["cvar"]["mean_cost"] == 110
    assert all(row["n_seeds"] == 3 for row in rows)
    assert next(g for g in check_gates(records) if g["gate"] == "P1-3")["status"] == NO_DATA
    # Disjoint seed sets must not jointly meet the five-seed gate either.
    records = [_record(seed) for seed in range(3)]
    records += [_record(seed, objective="cvar") for seed in range(3, 6)]
    assert next(g for g in check_gates(records) if g["gate"] == "P1-3")["status"] == NO_DATA


def test_noise_gate_matches_objective():
    records = [_record(seed, objective="cvar") for seed in range(5)]
    records += [_record(seed, noise=True) for seed in range(5)]
    assert next(g for g in check_gates(records) if g["gate"] == "P2-1")["status"] == NO_DATA
    records += [_record(seed, noise=True, objective="cvar") for seed in range(5)]
    assert next(g for g in check_gates(records) if g["gate"] == "P2-1")["status"] == PASS


def test_verdict_accounts_for_optimizer_shots():
    records = [_record(seed, objective="cvar", optimizer_shots=5000) for seed in range(5)]
    records += [_record(seed, method=method, cost=150) for method in CLASSICAL_METHODS
                for seed in range(5)]
    assert verdict(records)["verdict"] == NOT_ENOUGH_DATA


def test_cli_saves_objective(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    args = run_experiment.parse_args(["--method", "qaoa", "--objective", "cvar"])
    assert run_experiment.parse_args(["--method", "qaoa"]).objective == "mean"

    def solve(problem, depth, budget, seed, objective):
        assert objective == "cvar"
        return {"cost": 120., "objective": objective, "seed": seed,
                "optimizer_shots": 5000, "optimizer_shots_per_iteration": 1000}

    monkeypatch.setattr(run_experiment, "qaoa_split", solve)
    _, path = run_experiment.run_and_save_method({}, "qaoa", args, 100.)
    saved = json.loads((tmp_path / path).read_text(encoding="utf-8"))
    assert saved["objective"] == "cvar"
    assert saved["optimizer_shots"] == 5000
    assert saved["budget"] == 1000
