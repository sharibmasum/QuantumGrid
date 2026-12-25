# Running on real quantum hardware

QUAN-45 / LC-04 · PRD §7 FR-14, §8 NFR-04, Gate P2-4 (stretch)

How to sample one of our case14 QAOA circuits on an IBM Quantum device and save it as a
hardware-measured result. **No hardware run has been made yet.** The steps below have been
rehearsed on a simulated device only; the parts that need an account are marked.

## How it works

1. `scripts/run_experiment.py` optimizes the angles on the simulator, as usual, and saves them.
2. `scripts/run_hardware.py` reads that file, builds the same circuit, and samples it on the
   device with the same number of shots.
3. The cheapest sampled split under `baselines/cost.py`'s `cost()` is the result, picked the
   same way `qaoa_split()` picks it.

Only the sampling is quantum. Optimizing on the device as well would take about 100 circuit
runs per result.

Only case14 is supported. case30's sequential solver runs a chain of small circuits, each
depending on the last, so it would need a queue wait per block.

## 1. Set up the hardware environment

IBM's client needs a newer Qiskit than the one our benchmark numbers come from, so it gets
its own environment:

```bash
python -m venv .venv-hardware
.venv-hardware/bin/pip install -r requirements-hardware.txt
```

## 2. Save a simulator run

Use the normal environment. Pick the depth you want to test; p=1 is the best first try,
because the circuit is the shortest.

```bash
python scripts/run_experiment.py --method qaoa --depth 1 --budget 2000 --seed 0
```

It prints `saved=results/qaoa_….json`. That file is the input below.

## 3. Rehearse, without an account

```bash
.venv-hardware/bin/python scripts/run_hardware.py results/qaoa_X.json --fake
```

This runs 100 shots on a simulated 16-qubit device with realistic noise, in a few seconds.
The result says `"hardware": false` and goes to `results/rehearsal/`, which the gate checker
and dashboard don't read.

## 4. Get access (needs an account)

The project uses IBM Quantum, because the code is already Qiskit.

1. Create an IBM Cloud account and log in to the
   [IBM Quantum Platform](https://quantum.cloud.ibm.com).
2. Create an instance on the Instances page and copy its CRN.
3. Create an API key on the dashboard. It is shown only once, so put it in a password manager.
4. Set both in the terminal you will run from:

```bash
read -rs QISKIT_IBM_TOKEN && export QISKIT_IBM_TOKEN
export QISKIT_IBM_INSTANCE="crn:…"
```

`read -rs` keeps the key off the screen and out of your shell history. **Never put it in a
file in this repo.**

**Limits of the free Open Plan.** Read on 2026-12-25 from IBM's pages on
[plans](https://quantum.cloud.ibm.com/docs/en/guides/plans-overview),
[jobs](https://quantum.cloud.ibm.com/docs/en/guides/job-limits),
[modes](https://quantum.cloud.ibm.com/docs/en/guides/execution-modes) and
[run time](https://quantum.cloud.ibm.com/docs/en/guides/max-execution-time). Check them again before
relying on them.

| Limit | Value | What it means for us |
|---|---|---|
| Quantum computer time | Up to 10 minutes per rolling 28 days | The limit that matters. Check `qpu_seconds` after the first run before planning more |
| Longest single job | 3 hours of quantum computer time | Never reached; the plan runs out first |
| Shots | No limit of its own; IBM caps a job's total output size | 2,000 shots of 14 bits is far below it |
| Session mode | Not allowed | Not needed: the script sends one plain job |
| Region | us-east only | Pick it when creating the instance |
| Queue | IBM gives no waiting time | Expect to come back later with `--job-id` |

**Access status**

| | |
|---|---|
| Provider | IBM Quantum, Open Plan |
| Account owner | *not set up yet* |
| Backends available | *fill in after the first login* |
| Connection checked by | *not yet* |

To check a new account without using any quota, list its devices:

```bash
.venv-hardware/bin/python -c "from scripts.run_hardware import connect; print([b.name for b in connect().backends()])"
```

Each person should use their own API key. If one has to be shared, use a password manager, never
chat or Git.

## 5. Run on the device (uses your quota)

```bash
.venv-hardware/bin/python scripts/run_hardware.py results/qaoa_X.json
```

This picks the least busy device. Add `--backend NAME` to choose one. The script prints a job
ID as soon as the job is sent, then waits. The queue can be long, and stopping the script
doesn't cancel the job. To collect it later, use the **same result file**:

```bash
.venv-hardware/bin/python scripts/run_hardware.py results/qaoa_X.json --job-id JOB_ID
```

## 6. Check the result

```bash
python baselines/benchmark.py --check-gates
```

Gate P2-4 changes from `NO DATA` to `MANUAL`: a person has to compare the device run with the
simulator run. The script prints both costs side by side.

## What the saved file means

| Field | Meaning |
|---|---|
| `hardware` | `true` only for a real device |
| `noise` | `false`: this field is about our simulated noise model, which isn't used here |
| `backend`, `job_id` | Which device, and IBM's record of the job |
| `qpu_seconds` | Time on the quantum computer, as IBM reports it. `null` if IBM hasn't worked it out yet; collect the job again later |
| `optimize_seconds` | Simulator time spent finding the angles |
| `wall_clock_seconds` | The two added together, without the queue. Classical methods are timed from start to finish, so counting only the QPU part would be unfair |

## Reading it honestly

- **One run is one seed.** PRD §3 needs 5 seeds before any claim, and the verdict ignores
  configurations with fewer.
- **Expect noise to dominate.** Our cost function links almost every pair of buses, so the
  circuit is dense: on the 16-qubit rehearsal device, p=1 became 236 two-qubit gates and p=2
  became 591.
- **"Best of 2,000 samples" is forgiving.** Random guessing with the same budget already gets
  within about 8% of the optimum on case14, so a good-looking cost doesn't show the device did
  anything useful. Compare it with random search at the same number of shots.
