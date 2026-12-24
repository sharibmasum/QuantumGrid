"""CLI warm-start regression tests, with the optimizer stubbed for speed."""

import json
from types import SimpleNamespace

import pytest

from app import plots
from baselines.benchmark import NO_DATA, PASS, check_gates, load_results
from scripts import run_experiment


@pytest.fixture
def experiment(monkeypatch, tmp_path):
    monkeypatch.setattr(plots, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(run_experiment, "load_grid", lambda name: {
        "name": name, "n_buses": 30 if name == "case30" else 14,
    })
    monkeypatch.setattr(run_experiment, "exact_best", lambda problem: {"cost": 100.0})
    starts = {}

    def solve(problem, depth, budget, seed, *, initial_params=None):
        starts[depth, seed] = initial_params
        beta = 10 * seed + depth
        gamma = 100 + 10 * seed + depth
        return {
            "cost": 110.0, "depth": depth, "budget": budget, "seed": seed,
            "optimal_params": [beta + 3 * i for i in range(depth)]
            + [gamma + 6 * i for i in range(depth)],
        }

    def classical(problem, method, budget, seed):
        return {"cost": 105.0, "seed": seed}

    monkeypatch.setattr(run_experiment, "qaoa_split", solve)
    monkeypatch.setattr(run_experiment, "heuristic_split", classical)
    return tmp_path, starts


def test_warm_start_sweep_saves_gate_compatible_records(experiment):
    result_dir, starts = experiment
    args = ["--grid", "case14", "--method", "qaoa", "--depths", "1-6",
            "--seeds", "0-4", "--budget", "2000"]

    run_experiment.main(args)
    assert len(starts) == 30
    assert all(initial is None for initial in starts.values())
    cold_gates = {g["gate"]: g["status"] for g in check_gates(results_dir=result_dir)}
    assert cold_gates["P1-2"] == NO_DATA

    starts.clear()
    run_experiment.main(args + ["--warm-start"])
    for seed in range(5):
        assert starts[1, seed] is None
        for depth in range(2, 7):
            # Interpolation preserves endpoints while spreading the previous
            # depth's equally spaced angles into one additional layer.
            beta = 10 * seed + depth - 1
            gamma = 100 + 10 * seed + depth - 1
            expected = [beta + 3 * i * (depth - 2) / (depth - 1) for i in range(depth)]
            expected += [gamma + 6 * i * (depth - 2) / (depth - 1) for i in range(depth)]
            assert starts[depth, seed].tolist() == pytest.approx(expected)

    records = load_results(result_dir)
    assert len(records) == 60
    assert {(r["depth"], r["seed"], r["warm_start"]) for r in records} == {
        (depth, seed, warm) for depth in range(1, 7) for seed in range(5)
        for warm in (False, True)
    }
    for path in result_dir.glob("*.json"):
        record = json.loads(path.read_text(encoding="utf-8"))
        assert record["method"] == "qaoa"
        assert record["grid"] == "case14"
        assert record["cost"] == 110.0
        assert record["gap"] == pytest.approx(0.1)
        assert record["budget"] == 2000
        assert record["noise"] is False
        assert record["wall_clock_seconds"] >= 0
        assert isinstance(record["warm_start"], bool)
    warm_gates = {g["gate"]: g["status"] for g in check_gates(results_dir=result_dir)}
    assert warm_gates["P1-2"] == PASS


def test_all_warm_start_only_marks_qaoa(experiment):
    result_dir, _ = experiment
    run_experiment.main(["--all", "--depths", "1-6", "--seeds", "0-4", "--warm-start"])
    records = load_results(result_dir)
    assert len(records) == 50  # 30 QAOA and 20 classical records
    assert all(r["warm_start"] == (r["method"] == "qaoa") for r in records)
    gates = {g["gate"]: g["status"] for g in check_gates(results_dir=result_dir)}
    assert gates["P1-2"] == PASS
    assert gates["P1-3"] == PASS


def test_single_run_caller_without_warm_start_option(experiment):
    result_dir, starts = experiment
    args = SimpleNamespace(grid="case14", depth=3, budget=1000, seed=42)
    result, _ = run_experiment.run_and_save_method(
        {"name": "case14", "n_buses": 14}, "qaoa", args, exact_cost=100.0,
    )
    assert starts[3, 42] is None
    assert result["warm_start"] is False
    record, = load_results(result_dir)
    assert record["depth"] == 3 and record["seed"] == 42


def test_completed_depth_is_saved_before_next_depth(experiment, monkeypatch):
    result_dir, _ = experiment
    solve = run_experiment.qaoa_split

    def interrupted(problem, depth, budget, seed, *, initial_params=None):
        if depth == 2:
            raise RuntimeError("simulated interruption")
        return solve(problem, depth, budget, seed, initial_params=initial_params)

    monkeypatch.setattr(run_experiment, "qaoa_split", interrupted)
    with pytest.raises(RuntimeError, match="simulated interruption"):
        run_experiment.main(["--method", "qaoa", "--depths", "1-2", "--seeds", "0-4",
                             "--warm-start"])
    records = load_results(result_dir)
    assert len(records) == 5
    assert all(r["depth"] == 1 and r["warm_start"] for r in records)


@pytest.mark.parametrize("args", [
    ["--method", "random"],
    ["--method", "qaoa", "--depths", "1,3"],
    ["--method", "qaoa", "--depths", "2-4"],
    ["--method", "qaoa", "--depths", "1,2,1"],
    ["--method", "qaoa", "--depths", "3-1"],
    ["--method", "qaoa", "--seeds", "3-1"],
])
def test_invalid_warm_start_arguments(args):
    with pytest.raises(SystemExit) as exc:
        run_experiment.parse_args(args + ["--warm-start"])
    assert exc.value.code == 2


def test_sequential_warm_start_rejected_before_saving(experiment):
    result_dir, starts = experiment
    with pytest.raises(SystemExit, match="monolithic QAOA"):
        run_experiment.main(["--grid", "case30", "--method", "qaoa",
                             "--depths", "1-2", "--warm-start"])
    assert not starts
    assert not list(result_dir.glob("*.json"))
