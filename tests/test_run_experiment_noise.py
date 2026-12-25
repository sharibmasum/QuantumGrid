"""QUAN-41: run_experiment.py --with-noise saves noisy QAOA runs the gate checker reads."""
import json

import app.plots
from baselines.benchmark import load_results
from scripts import run_experiment


def test_with_noise_adds_a_noisy_twin_after_each_qaoa_step():
    args = run_experiment.parse_args(
        ["--all", "--depths", "1,2", "--seeds", "0", "--with-noise"])
    steps = run_experiment.plan_steps(["random", "qaoa"], args)
    assert steps == [
        ("random", None, 0, False),
        ("qaoa", 1, 0, False), ("qaoa", 1, 0, True),
        ("qaoa", 2, 0, False), ("qaoa", 2, 0, True),
    ]


def test_without_the_flag_every_step_is_noiseless():
    args = run_experiment.parse_args(["--all", "--depths", "1,2", "--seeds", "0-1"])
    assert not any(noisy for *_, noisy in run_experiment.plan_steps(["random", "qaoa"], args))


def test_case30_noisy_result_is_saved_as_noisy(tmp_path, monkeypatch):
    monkeypatch.setattr(app.plots, "RESULTS_DIR", tmp_path)
    run_experiment.main(["--grid", "case30", "--method", "qaoa", "--budget", "60",
                         "--seed", "0", "--with-noise"])

    saved = [json.loads(path.read_text()) for path in tmp_path.glob("*.json")]
    assert sorted(r["noise"] for r in saved) == [False, True]
    assert {r["grid"] for r in saved} == {"case30"}
    # The gate checker sees the same two settings
    assert sorted(r["noise"] for r in load_results(tmp_path)) == [False, True]
