# Quantum Grid

A QAOA-based power grid zone splitter, benchmarked against classical graph partitioning.
See `docs/setup.md` to get your environment running, and `docs/interfaces.md` for the
contract between the Grid/Classical and Quantum modules.

```
grid/        loading grids, power flow, the weighted graph, the cost function
baselines/   brute force, random, spectral, Kernighan-Lin, annealing
quantum/     cost operator, QAOA circuit, optimizer loop, noise models
app/         plots and the Streamlit interface
tests/       checks that run on every pull request
results/     one JSON file per run
docs/        setup notes and the interface contract
```
