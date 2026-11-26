# QuantumGrid

## Context
QuantumGrid is a research prototype for the Canadian Tech Summit: it splits a power grid into two electrically balanced zones using QAOA (a quantum circuit algorithm) run on a simulator, and benchmarks that split against four classical graph-partitioning heuristics on an identical cost function. It is explicitly **not yet proven** — classical random search currently beats QAOA on the one validated grid size (case14). Treat this as a correctness- and rigor-sensitive research codebase, not a finished product: the benchmark numbers are the deliverable, so don't let changes quietly skew them.

Read the **PRD** before starting any task and when in doubt about scope: [docs/PRD.md](docs/PRD.md). It has the quantum-advantage literature review (§5), the current benchmark numbers and verdict (§4.3), the roadmap and gates (§12), and the live dashboard requirements (§6.6, §7 FR-15…18). Setup: [docs/setup.md](docs/setup.md). Ticket briefs, owners, and setup-by-area: [docs/JIRA.md](docs/JIRA.md).

## Repo layout
- `grid/` — loads IEEE test-case topologies (case14, case30) via `pandapower`, runs AC power flow, builds the weighted graph (bus loads, line flows as edge weights). `loader.py` is the entry point; `inspect_case14.py` is a one-off inspection script.
- `baselines/` — the shared ground-truth `cost()` function (`cost.py`): cut weight plus a λ-weighted quadratic load-imbalance penalty. Every method, classical or quantum, is scored by this exact function — never let one method grade its own homework. `heuristics.py` has the four classical methods (random, spectral/Fiedler, Kernighan-Lin, simulated annealing). `benchmark.py` runs all methods across seeds and reports gap-to-optimal, mean cost, wall-clock time.
- `quantum/` — `qaoa.py` builds the cost Hamiltonian as a `SparsePauliOp`, runs the QAOA ansatz on a Qiskit Aer simulator, optimizes parameters with SciPy's COBYLA, and includes a depolarizing + readout noise model. `sweep.py` is the depth/budget convergence sweep.
- `app/` — `main.py` is the Streamlit demo UI; `plots.py` draws the zone-map visualization shared by the app and the CLI.
- `scripts/run_experiment.py` — CLI driver: runs one method or `--all` for a comparison table, persists results as JSON.
- `results/` — one JSON file per run, for reproducibility. Gitignored (tracked only via `.gitkeep`) — don't fight that by force-adding run output.
- `tests/` — 42 tests gating every PR: cost function, exact brute-force solver, every heuristic, the QAOA pipeline, the noise model, the sweep, the plots, and a contract test tying method outputs to a shared shape.
- `docs/` — PRD and setup notes. The README also points at `docs/interfaces.md` for the Grid/Classical ↔ Quantum contract, but that file doesn't currently exist — don't assume it's there.

## Project Management (Jira)
- Jira project `QUAN` is the source of truth for what needs doing (ticket keys look like `QUAN-18`, referenced in commit messages and PR titles); [docs/JIRA.md](docs/JIRA.md) is the brief behind those tickets, not a replacement for checking Jira itself.
- Find or create the relevant ticket before starting work and move it to In Progress; update it as you go and move it to Done when merged.
- Dependencies in this project are deliberately kept same-person wherever possible (see [docs/JIRA.md](docs/JIRA.md) §7) — if a ticket looks blocked on someone else's work and it isn't the one documented cross-person link, say so rather than assuming a new dependency is real.

## Coding Rules
- **The cost function is sacred.** Any change to `baselines/cost.py` or to what feeds it (grid loading, graph weights) invalidates every number in the PRD's metrics table — flag this loudly to the user rather than editing it incidentally as part of an unrelated task.
- Keep classical and quantum methods comparable: if you change how one method is scored, budgeted, or seeded, check whether the others need the same treatment so the benchmark stays apples-to-apples (see PRD §5's note on spectral/Kernighan-Lin being balance-unaware — that's a known, flagged unfairness, not a model to copy).
- Don't add speculative features ahead of the roadmap in PRD §8. If something looks like it belongs on that roadmap but isn't there, mention it rather than building it.
- Reproducibility matters: methods take a seed, and results are persisted as JSON under `results/` with method/seed/budget in the filename (see existing files for the convention) — preserve that when touching the CLI, app, or benchmark harness.
- Prefer simple, readable code over clever abstractions. Reuse the shared cost function, grid loader, and plotting code before adding new versions of them.
- AC power flow, QAOA circuit construction, and the cost function are the places where silent correctness bugs would be worst — give them real care and tests. Don't invent elaborate error handling for CLI argument parsing or one-off scripts.

## Testing
- Run `pytest` before considering any change to `grid/`, `baselines/`, or `quantum/` done — all 42 tests gate every PR.
- A change to the cost function or grid loading should make you expect many tests to need updating, not just the ones that fail first.

## Git & Collaboration
- Create a feature branch per piece of work, named after its Jira ticket (e.g. `feat/quan-19-cvar-objective`).
- Keep commits small and focused with clear messages.
- **Commit as the user, not Claude.** Do not add Claude as author or co-author unless the user specifically asks.
