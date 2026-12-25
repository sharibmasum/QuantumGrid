"""QUAN-45: labelling and bookkeeping of hardware runs, with the device replaced.

qiskit-ibm-runtime isn't in requirements.txt, so nothing here imports it.
"""
import json

import pytest

import app.plots
from baselines.benchmark import MANUAL, NO_DATA, check_gates
from baselines.cost import cost
from grid.loader import load_grid
from scripts import run_hardware

BITS = ("00000000000001", "00000001111111")


@pytest.fixture
def results_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(app.plots, "RESULTS_DIR", tmp_path)
    return tmp_path


@pytest.fixture
def simulator_run(tmp_path_factory):
    """A saved simulator result, as run_experiment.py writes it."""
    path = tmp_path_factory.mktemp("saved") / "qaoa.json"
    path.write_text(json.dumps({
        "method": "qaoa", "grid": "case14", "seed": 4, "depth": 1, "budget": 500,
        "noise": False, "cost": 150.0, "exact_cost": 134.0, "gap": 0.12,
        "optimal_params": [0.3, 0.7], "wall_clock_seconds": 2.0,
    }))
    return path


@pytest.fixture
def device(monkeypatch):
    """Stand in for the backend; keeps the arguments it was called with."""
    calls = []

    def sample(circuit, shots, seed, backend_name=None, fake=False, job_id=None):
        calls.append({"circuit": circuit, "shots": shots, "job_id": job_id})
        return {"counts": dict.fromkeys(BITS, 1), "backend": "test_device",
                "job_id": "job-1", "qpu_seconds": None if fake else 3.0}

    monkeypatch.setattr(run_hardware, "sample", sample)
    return calls


def test_hardware_result_is_labelled_and_reaches_gate_p2_4(results_dir, simulator_run, device):
    record = run_hardware.main([str(simulator_run), "--backend", "test_device"])

    assert record["hardware"] is True
    assert (record["backend"], record["job_id"]) == ("test_device", "job-1")
    # Same settings as the simulator run it is compared with
    assert (record["depth"], record["budget"], record["seed"]) == (1, 500, 4)
    assert device[0]["shots"] == 500
    assert not device[0]["circuit"].parameters  # the saved angles were bound
    # Optimizing plus sampling, not the QPU part alone
    assert record["wall_clock_seconds"] == 2.0 + 3.0

    gates = {g["gate"]: g["status"] for g in check_gates(results_dir=results_dir)}
    assert gates["P2-4"] == MANUAL


def test_rehearsal_is_never_a_hardware_result(results_dir, simulator_run, device):
    record = run_hardware.main([str(simulator_run), "--fake"])

    assert record["hardware"] is False
    assert record["wall_clock_seconds"] is None
    assert len(list((results_dir / "rehearsal").glob("*.json"))) == 1
    gates = {g["gate"]: g["status"] for g in check_gates(results_dir=results_dir)}
    assert gates["P2-4"] == NO_DATA


def test_cost_is_the_best_sampled_split_under_cost(results_dir, simulator_run, device):
    record = run_hardware.main([str(simulator_run), "--fake"])
    problem = load_grid("case14")
    # Bitstrings read right to left: the last character is bus 0
    splits = [[1 if bit == "0" else -1 for bit in bits[::-1]] for bits in BITS]
    assert record["cost"] == min(cost(problem, split) for split in splits)
    assert record["cost"] == cost(problem, record["split"])


@pytest.mark.parametrize("change", [
    {"method": "random"}, {"grid": "case30"}, {"noise": True}, {"optimal_params": None}])
def test_only_noiseless_case14_qaoa_runs_can_be_sampled(simulator_run, change):
    simulator_run.write_text(json.dumps({**json.loads(simulator_run.read_text()), **change}))
    with pytest.raises(SystemExit):
        run_hardware.load_simulator_run(simulator_run)


def test_connecting_without_a_key_explains_what_to_do(monkeypatch):
    runtime = type("Module", (), {"QiskitRuntimeService": None})
    monkeypatch.setitem(__import__("sys").modules, "qiskit_ibm_runtime", runtime)
    monkeypatch.delenv("QISKIT_IBM_TOKEN", raising=False)
    with pytest.raises(SystemExit, match="QISKIT_IBM_TOKEN"):
        run_hardware.connect()
