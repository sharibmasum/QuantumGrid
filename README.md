# Quantum Grid

A QAOA-based power grid zone splitter, benchmarked against classical graph partitioning.
See [docs/setup.md](docs/setup.md) to get your environment running, and
[docs/PRD.md](docs/PRD.md) §9 for the data contract between the Grid/Classical and Quantum
modules. PRD §14 lists the doc for each feature.

```
grid/        loading grids, power flow, the weighted graph
baselines/   the cost function, brute force, random, spectral, Kernighan-Lin, annealing, gates
quantum/     cost operator, QAOA circuit, optimizer loop, noise models
app/         plots and the Streamlit dashboard
scripts/     command-line runs, on the simulator and on hardware
tests/       checks that run on every pull request
results/     one JSON file per run
docs/        the PRD and one doc per feature
```
