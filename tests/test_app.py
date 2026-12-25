"""Headless tests of the Streamlit dashboard, using Streamlit's AppTest.

Results go to a temporary folder, so these never read or write results/.
"""
import json

import matplotlib
import pytest
from streamlit.testing.v1 import AppTest

import app.plots
import quantum.qaoa
from quantum.sweep import _interpolate_angles

# `streamlit run` does this itself; AppTest doesn't, and a GUI backend can crash
# on macOS because the script runs outside the main thread.
matplotlib.use("Agg")


@pytest.fixture
def results_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(app.plots, "RESULTS_DIR", tmp_path)
    return tmp_path


def run_app():
    at = AppTest.from_file("app/main.py", default_timeout=120).run()
    assert not at.exception
    return at


def write_result(folder, name, **fields):
    (folder / f"{name}.json").write_text(json.dumps({"cost": 150.0, "gap": 0.1, **fields}))


def test_recent_results_never_show_none(results_dir):
    """QUAN-55: depth doesn't apply to classical methods; old files lack a budget."""
    write_result(results_dir, "classical", method="annealing", seed=0, budget=50, depth=None)
    write_result(results_dir, "old", method="spectral")
    write_result(results_dir, "quantum", method="qaoa", seed=0, budget=50, depth=2)

    table = run_app().dataframe[0].value.set_index("Method")

    assert not table.isna().any().any()
    assert not table.isin(["None"]).any().any()
    assert table.loc["annealing", "Depth"] == "—"
    assert list(table.loc["spectral", ["Depth", "Seed", "Budget"]]) == ["—"] * 3
    assert list(table.loc["qaoa", ["Depth", "Seed", "Budget"]]) == ["2", "0", "50"]


@pytest.fixture
def qaoa_calls(monkeypatch):
    """Replace the slow solver with a stub that records how it was called."""
    calls = []

    def stub(problem, depth, budget, seed, noisy=False, *, initial_params=None):
        calls.append({"depth": depth, "noisy": noisy, "initial_params": initial_params})
        return {
            "split": [1, -1] * (problem["n_buses"] // 2), "cost": 200.0 - depth,
            "depth": depth, "budget": budget, "seed": seed, "noise": noisy,
            "optimal_params": [0.1 * k for k in range(2 * depth)],
        }

    monkeypatch.setattr(quantum.qaoa, "qaoa_split", stub)
    return calls


def widget(widgets, label):
    return next(w for w in widgets if w.label.startswith(label))


def run_sweep(at):
    widget(at.button, "Start depth sweep").click().run()
    assert not at.exception
    return at


def saved_qaoa(folder):
    records = [json.loads(path.read_text()) for path in folder.glob("qaoa_*.json")]
    return sorted(records, key=lambda r: (r["depth"], r["noise"]))


def test_live_sweep_covers_p_1_to_6_with_one_file_per_step(results_dir, qaoa_calls):
    """QUAN-56: 6 depths, noiseless and noisy, and no extra sweep files."""
    run_sweep(run_app())
    records = saved_qaoa(results_dir)
    assert [(r["depth"], r["noise"]) for r in records] == [
        (p, noisy) for p in range(1, 7) for noisy in (False, True)]
    assert not any(r["warm_start"] for r in records)
    assert all(call["initial_params"] is None for call in qaoa_calls)


def test_live_sweep_runs_only_the_chosen_depths(results_dir, qaoa_calls):
    at = run_app()
    widget(at.slider, "Sweep depths").set_value((4, 5))
    widget(at.checkbox, "Include noisy").uncheck()
    run_sweep(at.run())
    assert [r["depth"] for r in saved_qaoa(results_dir)] == [4, 5]


def test_warm_start_chains_angles_from_depth_to_depth(results_dir, qaoa_calls):
    at = run_app()
    widget(at.checkbox, "Warm-start").check()
    run_sweep(at.run())

    assert all(r["warm_start"] for r in saved_qaoa(results_dir))
    for call in qaoa_calls:
        if call["depth"] == 1:
            assert call["initial_params"] is None
        else:
            previous = [0.1 * k for k in range(2 * (call["depth"] - 1))]
            assert list(call["initial_params"]) == list(_interpolate_angles(previous))


def test_warm_start_must_begin_at_depth_1(results_dir):
    at = run_app()
    widget(at.checkbox, "Warm-start").check()
    widget(at.slider, "Sweep depths").set_value((3, 6))
    at.run()
    assert widget(at.button, "Start depth sweep").disabled
