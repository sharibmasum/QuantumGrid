"""Sample a saved QAOA run's circuit on an IBM Quantum backend and save the result.

Takes a case14 QAOA result saved by run_experiment.py and reuses its depth,
shots, seed and optimized angles, so the device run can be compared with
exactly that simulator run. Setup and steps: docs/hardware-run.md.

From the repository root, in the hardware environment:
    python scripts/run_hardware.py results/qaoa_X.json --fake             # rehearsal
    python scripts/run_hardware.py results/qaoa_X.json --backend ibm_xyz  # uses your quota
    python scripts/run_hardware.py results/qaoa_X.json --job-id abc123    # collect a sent job
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import app.plots  # noqa: E402
from baselines.cost import cost  # noqa: E402
from grid.loader import load_grid  # noqa: E402
from quantum.qaoa import build_grid_qaoa_circuit  # noqa: E402

# load_results() reads only the files directly in results/, so a rehearsal
# saved in this subfolder never reaches the gates or the verdict.
REHEARSAL_FOLDER = "rehearsal"
REHEARSAL_SHOTS = 100  # simulating a noisy device takes seconds per few shots


def connect():
    """Log in with the key in QISKIT_IBM_TOKEN. The key is never printed or saved."""
    from qiskit_ibm_runtime import QiskitRuntimeService

    token = os.environ.get("QISKIT_IBM_TOKEN")
    if not token:
        raise SystemExit("Set QISKIT_IBM_TOKEN first; see docs/hardware-run.md")
    return QiskitRuntimeService(channel="ibm_quantum_platform", token=token,
                                instance=os.environ.get("QISKIT_IBM_INSTANCE"))


def sample(circuit, shots, seed, backend_name=None, fake=False, job_id=None):
    """Run the measured circuit and return {"counts", "backend", "job_id", "qpu_seconds"}."""
    from qiskit.transpiler import generate_preset_pass_manager
    from qiskit_ibm_runtime import SamplerV2

    if job_id:
        job = connect().job(job_id)
        backend = job.backend()
    else:
        if fake:
            from qiskit_ibm_runtime.fake_provider import FakeGuadalupeV2
            backend = FakeGuadalupeV2()
        elif backend_name:
            backend = connect().backend(backend_name)
        else:
            backend = connect().least_busy(operational=True, simulator=False,
                                           min_num_qubits=circuit.num_qubits)
        # Rewrite the circuit in the gates and connections this device has
        compiled = generate_preset_pass_manager(
            backend=backend, optimization_level=3, seed_transpiler=seed).run(circuit)
        two_qubit = sum(1 for gate in compiled.data if len(gate.qubits) == 2)
        print(f"{backend.name}: {two_qubit} two-qubit gates after transpiling")
        job = SamplerV2(mode=backend).run([compiled], shots=shots)
        print(f"submitted job {job.job_id()}", flush=True)

    counts = job.result()[0].data.meas.get_counts()
    return {"counts": counts, "backend": backend.name, "job_id": job.job_id(),
            # usage() is 0 until IBM has worked it out: record that as unknown
            "qpu_seconds": None if fake else (job.usage() or None)}


def best_split(problem, counts):
    """The cheapest sampled split under cost(), as qaoa_split() picks it."""
    splits = ([1 if bit == "0" else -1 for bit in reversed(bits)] for bits in counts)
    return min(splits, key=lambda split: cost(problem, split))


def load_simulator_run(path):
    """Read the saved simulator result whose circuit we are about to sample."""
    run = json.loads(Path(path).read_text(encoding="utf-8"))
    if (run.get("method") != "qaoa" or run.get("grid") != "case14"
            or run.get("noise") or run.get("hardware") or not run.get("optimal_params")):
        raise SystemExit(f"{path} is not a noiseless case14 QAOA result with saved angles")
    return run


def run_on_backend(simulated, backend_name=None, fake=False, job_id=None):
    """Sample the simulator run's circuit on a backend and return a result record."""
    problem = load_grid(simulated["grid"])
    circuit = build_grid_qaoa_circuit(problem, simulated["depth"]).assign_parameters(
        simulated["optimal_params"])
    circuit.measure_all()
    shots = REHEARSAL_SHOTS if fake else simulated["budget"]
    sampled = sample(circuit, shots, simulated["seed"], backend_name, fake, job_id)

    split = best_split(problem, sampled["counts"])
    split_cost = cost(problem, split)
    exact_cost = simulated["exact_cost"]
    qpu_seconds = sampled["qpu_seconds"]
    return {
        **{field: simulated[field] for field in
           ("method", "grid", "seed", "depth", "exact_cost", "optimal_params")},
        "budget": shots,
        "warm_start": simulated.get("warm_start", False),
        "noise": False,  # refers to the simulated noise model, which isn't used here
        "hardware": not fake,
        "backend": sampled["backend"], "job_id": sampled["job_id"],
        "split": split, "cost": split_cost,
        "gap": (split_cost - exact_cost) / abs(exact_cost),
        "optimize_seconds": simulated["wall_clock_seconds"], "qpu_seconds": qpu_seconds,
        # Time to an answer without the queue. Counting only the QPU part would
        # flatter QAOA against methods that are timed from start to finish.
        "wall_clock_seconds": (None if qpu_seconds is None
                               else simulated["wall_clock_seconds"] + qpu_seconds),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Sample a saved QAOA run on hardware.")
    parser.add_argument("result", help="a case14 QAOA result saved by run_experiment.py")
    where = parser.add_mutually_exclusive_group()
    where.add_argument("--backend", help="IBM backend name (default: the least busy one)")
    where.add_argument("--fake", action="store_true",
                       help="rehearse on a simulated device; not a hardware result")
    where.add_argument("--job-id", help="collect a job sent earlier for the same result file")
    args = parser.parse_args(argv)

    simulated = load_simulator_run(args.result)
    record = run_on_backend(simulated, args.backend, args.fake, args.job_id)
    if args.fake:
        app.plots.RESULTS_DIR = app.plots.RESULTS_DIR / REHEARSAL_FOLDER
    path = app.plots.save_result(record)

    label = "REHEARSAL (simulated device)" if args.fake else "HARDWARE"
    print(f"{label} {record['backend']}: cost={record['cost']:.3f} gap={record['gap']:.1%}")
    print(f"noiseless simulator run: cost={simulated['cost']:.3f} gap={simulated['gap']:.1%}")
    print(f"saved={path}")
    return record


if __name__ == "__main__":
    os.chdir(REPO_ROOT)  # save_result() writes to a relative results/ directory
    main()
