
import json
from pathlib import Path

from app import plots
from baselines.cost import exact_best
from baselines.heuristics import heuristic_split
from grid.loader import load_grid
from quantum.qaoa import qaoa_split


def check_round_trip(result):
    """Check that a result is saved and loaded without changes."""
    path = Path(plots.save_result(result))

    assert path.exists()
    assert path.suffix == ".json"

    with path.open("r", encoding="utf-8") as f:
        loaded = json.load(f)

    assert loaded == result

    return path


def test_save_heuristic_result(tmp_path, monkeypatch):
    monkeypatch.setattr(plots, "RESULTS_DIR", tmp_path)

    problem = load_grid("case14")

    result = heuristic_split(
        problem,
        method="random",
        budget=100,
        seed=42,
    )

    check_round_trip(result)


def test_save_qaoa_result(tmp_path, monkeypatch):
    monkeypatch.setattr(plots, "RESULTS_DIR", tmp_path)

    problem = load_grid("case14")

    result = qaoa_split(
        problem,
        depth=1,
        budget=100,
        seed=42,
    )

    check_round_trip(result)


def test_save_exact_result(tmp_path, monkeypatch):
    monkeypatch.setattr(plots, "RESULTS_DIR", tmp_path)

    problem = load_grid("case14")
    result = exact_best(problem)

    check_round_trip(result)


def test_save_result_unique_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(plots, "RESULTS_DIR", tmp_path)

    result = {
        "method": "random",
        "seed": 42,
        "split": [1, -1, 1, -1],
        "cost": 10.5,
    }

    path1 = check_round_trip(result)
    path2 = check_round_trip(result)

    assert path1 != path2
    assert path1.exists()
    assert path2.exists()

    with path1.open("r", encoding="utf-8") as f:
        assert json.load(f) == result


def test_save_result_with_counts(tmp_path, monkeypatch):
    monkeypatch.setattr(plots, "RESULTS_DIR", tmp_path)

    result = {
        "split": [1, -1, 1, -1],
        "cost": 10.5,
        "depth": 1,
        "budget": 100,
        "seed": 42,
        "counts": {
            "0101": 60,
            "1010": 40,
        },
    }

    check_round_trip(result)
