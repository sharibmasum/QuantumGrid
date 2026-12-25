# PRD: QuantumGrid — does QAOA actually beat classical graph partitioning on a power grid?

Version 2.2, Nov 26, 2026. This replaces PRD v2.1 (Nov 25) — no scope change; syncs §13 with the real Jira state (docs/JIRA.md): two sprints created, Sharib Masum's PM/docs tickets removed from both.

> **For agents:** read this file before every task. It is the source of truth for scope, decisions, and the contract every method is scored against (§9, §10). To change that contract, open a PR that edits this file. **Every core function you build gets its own doc in `docs/` (see §14) — this PRD describes what to build and why, the per-feature docs describe how it actually works.**

---

## 1. Product

**One-liner:** *QuantumGrid splits a power grid into two electrically balanced zones with QAOA on a quantum circuit simulator, and benchmarks that split against classical graph-partitioning heuristics on an identical cost function — to find out, honestly, whether a quantum algorithm wins on speed, accuracy, or neither.*

**Problem.** Splitting a power grid into zones — for maintenance islanding, decentralized dispatch, or N-1 contingency planning — is a weighted graph-bisection problem: NP-hard, with `2^(n-1)` candidate splits to check exactly (~8,200 at `n=14`, ~500M at `n=30`, intractable for a real transmission network with thousands of buses). Classical heuristics (spectral, Kernighan-Lin, simulated annealing, random search) already give fast approximate answers. QAOA (the Quantum Approximate Optimization Algorithm) is one of the most-cited candidates for a near-term quantum speedup or accuracy edge on exactly this class of problem.

**Why this is worth building, and why it has to be honest.** QAOA is heavily marketed as a near-term quantum-advantage candidate, but the primary literature is far more mixed than the marketing:

- **On accuracy:** Goemans-Williamson's (GW) semidefinite-programming algorithm gives a worst-case MaxCut approximation ratio of 0.878, which is provably optimal among polynomial-time algorithms under the Unique Games Conjecture. QAOA's own worst-case guarantees are lower — 0.6924 at depth `p=1`, rising to 0.7559 at `p=2` and 0.7924 at `p=3` on 3-regular graphs — so low-depth QAOA does **not** beat GW's worst-case guarantee ([Farhi, Goldstone & Gutmann](https://arxiv.org/pdf/1811.08419); extensions summarized in [MAXCUT QAOA performance guarantees for p>1](https://arxiv.org/pdf/2010.11209)). Average-case and fixed-angle studies are friendlier to QAOA — one 2025 *Quantum* paper finds fixed-angle QAOA beats GW on average on random regular graphs and can surpass it at `p≥4` in the large-graph limit ([Missing Puzzle Pieces in the Performance Landscape of QAOA](https://quantum-journal.org/papers/q-2025-10-22-1892/)) — but a 2026 black-box, per-shot benchmark found default-parameter QAOA statistically unlikely to beat GW within a practical shot budget ([Per-Shot Evaluation of QAOA on Max-Cut](https://arxiv.org/pdf/2604.08367)).
- **On speed:** a study benchmarking QAOA against Gurobi and MQLib on 3-regular graphs found QAOA can only be *competitive* in time-to-solution with roughly 100 qubits, sub-100 μs execution, and circuit depth `p≥6` — and that QAOA's solution quality does not improve with graph size for `p` up to 11 ([cited in the same benchmarking literature](https://arxiv.org/pdf/2505.24191)). Noise makes this worse, not better: a 2025 *Physical Review A* study found the noise level at which QAOA-style optimization still succeeds shrinks **exponentially** as problem size grows, a steeper barrier than barren plateaus alone ([Bärligea, Poggel & Lorenz](https://journals.aps.org/pra/abstract/10.1103/rgyh-8xw8)).
- **On grid partitioning specifically:** the handful of papers that apply quantum methods to power-system islanding or partitioning ([REGRID-QAOA](https://arxiv.org/pdf/2606.15083), [SPLIT-Q](https://arxiv.org/pdf/2608.12711), distributed QAOA on the 1,710-edge PEGASE-1354 case) report *solution-quality* gains in narrow regimes, explicitly caveat that this is not proof of classical intractability, and run into qubit-count and embedding limits (current D-Wave QPUs cap QUBO-embedded grid partitioning under ~200 buses — [Jülich, PESGM 2026](https://index.mirasmart.com/PESGM2026/PDFfiles/PESGM2026-000553.pdf)). An E.ON/LMU study on grid community detection found directly running D-Wave annealing hardware gives *inferior* partitioning quality to classical methods ([arXiv:2407.06773](https://www.arxiv.org/pdf/2407.06773)).
- **The honest consensus, as of this literature pass:** no paper found demonstrates a proven, practical quantum speed or accuracy advantage over classical heuristics for graph-bisection-shaped problems at qubit counts anyone can actually run today. A 2025 preprint on noisy variational optimization states this plainly: *"no practically relevant quantum advantage has been demonstrated in quantum optimization yet."* This project's own benchmark (§4.3) doesn't change that picture: on case14 QAOA beats the classical heuristics per final sample, but only with tuning work that the budget doesn't count, and on case30 two of them clearly beat it.

**What QuantumGrid is, in plain terms:** a rigorous, reproducible benchmark rig that lets the quantum-advantage question be asked and answered honestly on a real grid-partitioning problem, as circuit depth, qubit count, and noise realism scale — not a demo built to make QAOA look good. See §5 for the full literature review this PRD is built on, and §12's gates for what would have to be true, concretely, before this project could honestly claim an advantage.

---

## 2. Scope

**Priorities.** Phase 1 is P0: make the benchmark fair and push the depth/budget envelope on case14, the one grid size QAOA has been validated on. Phase 2 is P1: scale to case30, add the noise and objective-function upgrades the literature says matter most, and — only if Phase 1/2 gates pass — attempt a real-hardware run. Nothing here is dated; work moves to the next phase when the previous phase's gates (§12) pass.

**In scope**
- Everything already shipped (§4.2) stays and keeps its test coverage.
- Fix the benchmark harness's known fairness gap: make spectral and Kernighan-Lin balance-aware (or add a post-hoc balancing pass) so they are scored on the same objective QAOA and the other heuristics are (P0).
- Depth and parameter-initialization sweep on case14 past `p=1`, with warm-started parameters and budgets above 1,000 shots — directly testing the literature's finding that QAOA's accuracy edge (where it exists at all) shows up at `p≥4`–`6`, not `p=1` (P0).
- CVaR-based QAOA optimization (optimize the tail of the cost distribution, not the mean), the standard fix in the literature for QAOA's slow classical-optimizer convergence (P0).
- Scale QAOA to case30 (30 qubits) via a tensor-network simulator or qubit-bounded sequential approach, matching what the classical heuristics already pass today (P1).
- Wire the existing depolarizing + readout noise model into the standard benchmark run, so the harness reports gap-under-noise, not just a noiseless number that no real hardware would produce (P1).
- A documented, falsifiable **quantum-advantage verdict**: after each phase, the PRD's gates (§12) are checked against the actual benchmark numbers and the verdict (not yet / accuracy edge found / speed edge found / neither) is updated in §4.3, not left as an implicit "QAOA is cool" narrative (P0, ongoing).
- One run on real quantum hardware (trapped-ion or superconducting), once case30 is viable on a simulator, to report a genuine rather than simulated QAOA number (P1, stretch).
- **A live quantum-advantage dashboard.** §1's whole point is that the advantage question has to be answered honestly, in public, at a live demo — not read off a static table in a PRD. The Streamlit app gets a live view that runs (or re-renders) a benchmark/sweep and updates gap-to-optimal, cost, and wall-clock per method as results land, plus one prominent, always-current verdict indicator computed from §3's definition of advantage. This is a visualization of this project's own real results, not a mockup or a canned animation (P0).

**Non-goals**
- Building or training a custom LLM or AI-assist layer — this project is a physics/algorithms benchmark, not a dashboard product.
- Claiming quantum advantage from a single favorable run, a vendor's marketing material, or a worst-case-guarantee number applied to an average-case claim (or vice versa) — §5 exists specifically to stop that.
- A production-grade grid-operations tool (job scheduling, RBAC, multi-tenancy). QuantumGrid stays in the research-benchmark lane; anything resembling a deployable product is out of scope until the core bet (§1) is actually proven.
- Real-time or streaming grid data. Inputs are IEEE test-case topologies (case14, case30) via `pandapower`, not a live SCADA feed.
- Optimizing for anything other than the two-zone bisection cost function (§9) without an explicit PRD update — e.g., no silent pivot to k-way partitioning or a different objective.

**Stretch:** a tensor-network or GPU-accelerated statevector simulator for case30+, a public results dashboard summarizing every run's gap-to-optimal over time, and a second real-grid test case beyond case14/case30.

---

## 3. Locked decisions

| Topic | Decision | Why |
|---|---|---|
| Fairness | Every method — classical or quantum — is scored by the exact same `cost()` function (`baselines/cost.py`): cut weight plus a λ-weighted quadratic load-imbalance penalty. No method is allowed to grade its own homework. | This is the project's core engineering decision and the only thing that makes any advantage claim meaningful; §1's literature review shows how easily "advantage" claims collapse once the baseline or objective changes. |
| What "advantage" means here | An advantage claim requires either (a) a **lower mean cost** at an **equal-or-lower optimization budget**, reproduced across ≥5 seeds, against every *balance-aware* classical baseline — or (b) an equal mean cost at **meaningfully lower wall-clock**, same conditions. A single seed, a single grid size, or a comparison against an unfair/balance-unaware baseline does not count. | Mirrors how the literature's strongest claims (§1, §5) are consistently qualified by baseline choice, instance distribution, and parameter tuning — this project commits in advance to not making that same mistake. |
| Classical baselines must be fixed first | **Done (FR-08).** Spectral and Kernighan-Lin used to be balance-unaware and landed 100x–500x off the true optimum on *this* objective — a benchmark-harness bug, not evidence QAOA was ahead. No accuracy claim may go back to those versions. | An "advantage" measured against a broken baseline is not an advantage; the Roadmap (§12) gates Phase 1 on this fix. |
| Simulator vs. hardware | Stay on classical simulators (statevector, eventually tensor-network) until case30 is viable; a real-hardware run is a deliberate, late, stretch milestone, not a demo prerequisite. | Simulator wall-clock does not predict hardware wall-clock or noise behavior (§1); claiming a hardware-relevant number from a simulator run would be dishonest. |
| Scope of the bet | The core bet — that QAOA can match or beat classical heuristics as circuit width/depth scale — is explicitly **not yet proven**, in this project or in the published literature (§5). This PRD's job is to measure that honestly, not to assume the answer. | Matches this project's own current result (better per final sample on case14, clearly behind on case30, no advantage under the rule above) and the broader literature's consensus (§1, §5). |
| Citation discipline | Any claim in `docs/`, a PR description, or a Jira ticket that QAOA has "an advantage," "an edge," or "beats" a classical method must cite the specific primary source and state whether it is a worst-case, average-case, or single-instance result. | The literature review in §5 exists because these distinctions are exactly where sloppy claims happen; the discipline has to be enforced by convention since nothing in the code catches it. |

---

## 4. Where the project stands today

### 4.1 Architecture, in one paragraph

A shared, versioned cost function (`baselines/cost.py`) scores every method identically. A grid loader (`grid/loader.py`) pulls IEEE test-case topologies via `pandapower`, solves AC power flow, and builds a weighted graph. Four classical heuristics (`baselines/heuristics.py`) and a QAOA solver (`quantum/qaoa.py`, built on Qiskit + Qiskit Aer, optimized classically with SciPy's COBYLA) are run through a shared benchmark harness (`baselines/benchmark.py`, `quantum/sweep.py`). A Streamlit app (`app/main.py`) and a CLI (`scripts/run_experiment.py`) produce a result (cost, gap, zone-map plot) from one command or button click, persisted as JSON under `results/`. §6.6/§7 add a **live view** to that same Streamlit app: it watches `results/` (or drives a run directly) and re-renders the comparison charts and verdict indicator as each method/seed/depth finishes, instead of only showing a result after the whole run completes.

### 4.2 What is actually built

| Area | What ships today |
|---|---|
| Cost function | Shared `cost()`: cut weight + λ-weighted quadratic load-imbalance penalty, used by every method |
| Grid loading | IEEE case14/case30 via `pandapower`, AC power flow, weighted-graph construction |
| Classical baselines | Random search, spectral (Fiedler vector) bisection, Kernighan-Lin, simulated annealing. Spectral and Kernighan-Lin are balance-aware |
| QAOA solver | Cost Hamiltonian as `SparsePauliOp`, parameterized QAOA ansatz on Qiskit Aer, COBYLA outer loop, optional warm starts, depolarizing + readout noise model. case30 runs as a sequence of 10-qubit circuits |
| Benchmark harness | Runs every method across multiple seeds; reports gap-to-optimal, mean cost, wall-clock time; depth/budget sweep for QAOA convergence; `--check-gates` reports §12's gates and §3's verdict |
| App / CLI | Streamlit live dashboard (`app/main.py`), one-command CLI with `--all` comparison table (`scripts/run_experiment.py`) |
| Hardware | A script and procedure for sampling a saved case14 run on an IBM device (`scripts/run_hardware.py`). Rehearsed on a simulated device; no real hardware run yet |
| Tests | Automated tests covering the cost function, exact brute-force solver, every heuristic, the QAOA pipeline, the noise model, the sweep, the gates, the dashboard, the hardware script and the plots |

### 4.3 Current metrics — and the quantum-advantage verdict they support

*Last updated 2026-12-25.*

**Bottom line: no quantum advantage yet, but QAOA now clearly works.** On case14 it beats every classical method when each gets 2,000 samples. That doesn't meet §3's rule, because the samples don't include the work of tuning the circuit, and it is one grid. On case30, spectral and Kernighan-Lin still win clearly. There is no speed edge on either.

These numbers replace all earlier ones: two bugs in `quantum/qaoa.py` were fixed on 2026-12-25 (see below).

#### case14 (Gates P1-1 to P1-3, P2-1)

IEEE **case14** (14 buses, 20 branches), 20 seeds (0–19), budget 2,000 for every method, exact optimum by brute force (`cost = 134.04`), run 2026-12-25. `gap` is the relative distance from the optimum; lower is better. All times are simulator time, with five runs sharing one laptop. A warm-started run also needs the runs at every smaller depth, which its time leaves out.

| Method | Mean gap | Std. dev. | Mean cost | Mean wall-clock / run |
|---|---:|---:|---:|---:|
| QAOA, warm start, noiseless, best depth (p=5) | **0.5%** | 2.1 | 134.67 | 4.40 s |
| QAOA, random start, noiseless, best depth (p=3) | 3.5% | 6.8 | 138.74 | 2.90 s |
| QAOA, random start, noisy, best depth (p=1) | 3.7% | 5.4 | 139.07 | 16.7 s |
| Random search | 8.3% | 9.1 | 145.17 | 0.12 s |
| Spectral (balance-aware) | 23.2% | 0.0 | 165.09 | <0.01 s |
| Kernighan-Lin (balance-aware) | 72.0% | 47.8 | 230.59 | <0.01 s |
| Simulated annealing | 98.6% | 157.2 | 266.17 | 0.02 s |

Mean gap at each depth, same 20 seeds and budget:

| QAOA | p=1 | p=2 | p=3 | p=4 | p=5 | p=6 |
|---|---:|---:|---:|---:|---:|---:|
| Warm start, noiseless | 4.0% | 1.3% | 0.9% | 1.4% | 0.5% | 0.9% |
| Random start, noiseless | 4.0% | 6.4% | 3.5% | 6.9% | 6.8% | 15.3% |
| Random start, noisy | 3.7% | 6.3% | 6.6% | 8.2% | 9.5% | 12.2% |

**Checked on new seeds.** The best of 18 settings always looks better than it is. So we decided before the run to repeat the winner on 100 seeds that had never been used (1000–1099):

| 100 new seeds, budget 2,000 | Mean gap | Std. dev. | Found the exact optimum |
|---|---:|---:|---:|
| QAOA, warm start, noiseless, p=5 | **1.4%** | 3.4 | 69 of 100 |
| Random search | 8.4% | 8.7 | 20 of 100 |

The difference holds: −7.1 points against random search over 300 other seeds (100–399), with a 95% interval of −8.3 to −5.9.

**Why this isn't an advantage under §3:**
1. **The optimization budget isn't equal.** Only the final 2,000 samples are counted. To choose its angles, warm-started p=5 also uses up to 500 exact evaluations of the average cost (100 per depth). A real device would need many samples for each one.
2. **More guessing does the same job.** On case14, about 8,000 random guesses give the same 1.4% gap. There are only 8,192 different splits.
3. **It is one grid.** §3 doesn't accept a single grid size, and case30 goes the other way.

`--check-gates` prints `accuracy edge found` for case14, because it compares the recorded budget (final samples) on one grid. It checks neither the tuning work nor the second grid. **Read it as "better per final sample on case14", not as a quantum advantage.**

**What else the numbers support:**
- **Depth helps only with warm starts.** The warm p=5 gap is below the warm p=1 gap on the new seeds too (1.4% against 4.4%). From random starts, p=6 is the worst depth. Most of the gain arrives by p=3, so this isn't the `p≥4` crossover from the literature (§5.1), which is about beating a different algorithm on large graphs.
- **Noise: no clear effect at any depth.** Every interval for noisy minus noiseless includes zero over 20 seeds. Tuning is noiseless in both, so this only tests the final sampling.
- **Speed: no edge.** QAOA takes longer than every classical method. This is simulator time, so it says nothing about real hardware (§5.2).

#### The two bugs, fixed on 2026-12-25

**The angles were badly scaled.** Costs on case14 run from 134 to about 67,000, and QAOA multiplies the cost by its angle `γ`. Useful values are near 0.00005, but the optimizer started `γ` between 0 and π and rarely recovered. `γ` is now measured in units of 1 / (standard deviation of the cost over all splits), which is computed from the cost operator without solving anything. The starting range, optimizer and its 100-step limit are unchanged.

| Average cost of one sample, case14, 20 seeds | Before | After |
|---|---:|---:|
| Uniform random splits | 13,549 | 13,549 |
| QAOA, random start, p=1 | 13,479 | **7,068** |
| QAOA, random start, p=6 | 12,926 | **8,486** |

**Noisy runs with nearby seeds shared shots.** The noisy simulator gives shot number `i` the seed `seed + i`, so runs with seeds 0, 1, 2 reused many of the same shots. This once produced a false edge for noisy p=4 on case14, which disappeared with independent seeds. The seed is now spread out first. Noiseless and case30 runs were never affected. `tests/test_qaoa_angles_and_seeds.py` covers both fixes.

**Result files saved before this fix aren't comparable with new ones.** Move them out of `results/` before reading a verdict.

#### Five seeds are too few

Best-of-2,000 results vary a lot from seed to seed. Random search over 300 seeds (100–399) averages 8.4%, but the mean of any 5 of them lands between 2% and 17% (95% range). An earlier 5-seed run found an edge for noiseless p=6 ([PR #39](https://github.com/sharibmasum/QuantumGrid/pull/39)); before the fix, that edge was gone over 20 seeds. §3 asks for at least 5 seeds and doesn't ask for an interval. Until that changes, check any edge on new seeds before reporting it.

**Reproduce it:**

```bash
python scripts/run_experiment.py --grid case14 --all --depths 1-6 --seeds 0-19 --budget 2000 --with-noise
python quantum/sweep.py --depths 1-6 --budget 2000 --seed 0 --warm-start   # repeat for seeds 1 to 19, then 1000 to 1099
python baselines/benchmark.py --check-gates
```

**Gates on this data:** P1-1, P1-3 and P2-1 pass. P1-2 reads `NO DATA`, although the warm sweep was measured: `sweep.py` saves one summary file per sweep, and the gate checker reads one file per run. [PR #39](https://github.com/sharibmasum/QuantumGrid/pull/39) adds that. P1-4 needs a live demonstration, and P2-4 needs a hardware run.

#### case30 (Gate P2-3)

IEEE **case30** (30 buses), 20 seeds (0–19), budget 2,000 for every method, run 2026-12-25. There is no exact optimum at this size, so costs are compared directly; lower is better. All times are simulator time.

| Method | Mean cost | Std. dev. | Mean wall-clock / run |
|---|---:|---:|---:|
| Spectral (balance-aware) | **30.98** | 0.00 | <0.01 s |
| Kernighan-Lin (balance-aware) | 45.13 | 19.89 | <0.01 s |
| QAOA, noiseless, best depth (p=1) | 66.42 | 20.14 | 1.43 s |
| QAOA, noisy, best depth (p=6) | 67.94 | 16.12 | 10.87 s |
| Random search | 98.92 | 12.03 | 0.26 s |
| Simulated annealing | 109.38 | 18.59 | 0.03 s |

**Verdict on case30: neither an accuracy edge nor a speed edge.** Spectral and Kernighan-Lin both beat QAOA at every depth from 1 to 6, with and without noise. QAOA does beat random search, mostly because it solves the grid block by block: coin flips in the same block search already reach 75.30. Since the angle fix the circuit adds something of its own. On 20 new seeds (1000–1019), p=1 averages 68.97 against 79.16 for coin flips, a difference of −10.2 with a 95% interval of −16.8 to −4.4. That is still more than twice spectral's cost. QAOA here used mean-energy optimization; the CVaR objective (FR-10) hasn't been tried on case30. All depths, the control and the commands are in [scaling-case30.md](scaling-case30.md).

---

## 5. The quantum-advantage literature review

This section exists so that §1's claims and §3's "what counts as advantage" rule are traceable to sources, not vibes. It should be revisited (not just re-cited) whenever a new depth, grid size, or hardware run changes what this project can honestly say.

### 5.1 Accuracy — approximation ratio

- **Worst case favors classical.** GW's SDP-based algorithm guarantees a 0.878 approximation ratio for MaxCut on *any* graph, and is provably optimal among poly-time algorithms under the Unique Games Conjecture. QAOA's proven worst-case guarantees on 3-regular graphs are lower at low depth: 0.6924 at `p=1`, 0.7559 at `p=2`, 0.7924 at `p=3` ([Farhi, Goldstone & Gutmann, original QAOA analysis](https://arxiv.org/pdf/1811.08419); extended bounds in [MAXCUT QAOA performance guarantees for p>1](https://arxiv.org/pdf/2010.11209)). `p=2` QAOA (0.7559) does not reach GW's guarantee (0.8786 in some extended formulations) — a cited conclusion in that literature.
- **Average case is friendlier, at higher depth.** A 2025 *Quantum* paper reports fixed-angle QAOA beating GW on average on random regular graphs, and crossing GW for MaxCut at `p≥4` in the large-graph limit — while also noting a classical poly-time algorithm that beats QAOA in many cases ([Missing Puzzle Pieces in the Performance Landscape of QAOA](https://quantum-journal.org/papers/q-2025-10-22-1892/)). Warm-started QAOA variants have shown they can out-perform GW on specific instances at `p≥2` ([Warm-Started QAOA with Custom Mixers](https://arxiv.org/pdf/2112.11354)) — a single-instance result, not a worst-case or distributional claim.
- **Skeptical, hardware-realistic benchmarks.** A 2026 black-box, per-shot evaluation found default-parameter QAOA statistically unlikely to beat even GW's *expected* performance within a practical shot budget, while noting this doesn't rule out advantage for a better-tuned implementation ([Per-Shot Evaluation of QAOA on Max-Cut](https://arxiv.org/pdf/2604.08367)).
- **Reading for this project:** the favorable accuracy results all require `p≥4`, often warm starts, and tuned (not default) parameters. This project's own result fits that (§4.3): on case14, warm starts and properly scaled angles took the gap from 8.6% at best to 1.4% on new seeds, while random starts got no better with depth. That isn't a test of these papers. They average over many random MaxCut graphs, while §4.3 is a single instance with a load-balance term. CVaR (FR-10) is still untested here.

### 5.2 Speed — time-to-solution

- A benchmark comparing QAOA against Gurobi and MQLib on 3-regular graphs found QAOA can be time-to-solution-competitive only with ≈100 real qubits, sub-100μs execution, and `p≥6` — and that QAOA's MaxCut quality does not improve with graph size for `p` up to 11, i.e., it doesn't obviously get *better* as you throw more circuit at it (referenced via [arXiv:2505.24191](https://arxiv.org/pdf/2505.24191)).
- No paper found in this review reports a hardware-measured, apples-to-apples wall-clock win for QAOA over a tuned classical solver on a real instance at a size anyone has actually run. Simulator wall-clock numbers (including this project's own, §4.3) are an artifact of classical re-simulation, not evidence about real hardware.

### 5.3 What's stopping it from getting better fast — noise and barren plateaus

- A 2025 *Physical Review A* study found the noise level tolerable for successful variational optimization shrinks **exponentially** as problem size grows — a steeper, more specific barrier than the already-known barren-plateau problem ([Bärligea, Poggel & Lorenz](https://journals.aps.org/pra/abstract/10.1103/rgyh-8xw8)).
- A companion 2025 preprint on noisy variational optimization states plainly: *"no practically relevant quantum advantage has been demonstrated in quantum optimization yet."*
- This project's own noisy runs (§4.3) don't test this finding: only the final sampling is noisy, while the optimization stays noiseless ([noise-model.md](noise-model.md)).
- This directly motivates Phase 2's noise-model integration (§2, §12): if this project is going to claim anything about QAOA's prospects, the noise-aware number is the one that matters, not the noiseless simulator number.

### 5.4 Grid and power-system-specific work

- **REGRID-QAOA** proposes a hybrid QAOA pipeline for power-system islanding with an explicit power-flow feasibility check, arguing earlier quantum partitioning work ignored operational constraints ([arXiv:2606.15083](https://arxiv.org/pdf/2606.15083)) — the closest published analog to this project's own cost function design.
- **SPLIT-Q** tackles the qubit-scaling problem with a sequential, qubit-bounded QAOA approach, evaluated on eleven IEEE systems from 9 to 300 buses ([arXiv:2608.12711](https://arxiv.org/pdf/2608.12711)) — directly relevant to this project's case30 scaling wall (§12).
- A distributed-sampling study on the 1,710-edge PEGASE-1354 case reports QAOA-with-repair beating random-sampling-with-repair, and spatial packing cutting execution time ~3x — while explicitly cautioning this is "evidence of a useful regime, not proof of classical intractability or quantum advantage" ([related work summarized via](https://arxiv.org/pdf/2610.10772)).
- Quantum **annealing** (not QAOA) results on grid partitioning are about solution *quality*, not speed: an E.ON/LMU study found directly running D-Wave hardware gives inferior partitioning versus classical methods ([arXiv:2407.06773](https://www.arxiv.org/pdf/2407.06773)); a TNO/E.ON study found D-Wave hybrid solvers matching or beating classical solvers on quality, not runtime ([arXiv:2212.01625](https://web3.arxiv.org/pdf/2212.01625)); and current D-Wave QPU embedding caps QUBO-formulated grid partitioning under ~200 buses, with embedding overhead dominating time-to-solution ([Jülich, PESGM 2026](https://index.mirasmart.com/PESGM2026/PDFfiles/PESGM2026-000553.pdf)).

### 5.5 Bottom line for this project

No source found in this review demonstrates a proven, reproducible quantum speed or accuracy advantage over tuned classical heuristics for graph-bisection-shaped problems at a qubit count anyone can run today. The literature's more favorable results share three conditions: circuit depth `p≥4`–`6`, warm-started or tuned (not default) parameters, and — for speed claims — real hardware rather than a classical statevector simulator. This project has now met the first two on case14, where QAOA is better per final sample. The third is still open, and case30 goes the other way. **So far this project has shown no advantage under §3, which fits where the field is.**

---

## 6. User flows

**6.1 Today — run and compare (unchanged by this PRD)**
1. Pick a grid (case14 or case30) and a method (or `--all`) via the CLI or Streamlit app.
2. The harness runs the method (or every method) across seeds at a given budget, scoring each against the shared `cost()` function.
3. Results (cost, gap-to-optimal, wall-clock, zone-map plot) are shown and persisted as JSON under `results/`.

**6.2 New: fair classical comparison (Phase 1)**
1. A researcher runs `--all` after the balance-aware fix to spectral/Kernighan-Lin lands.
2. Every method is now scored on the identical objective; the comparison table is finally apples-to-apples (§3, §12 Gate P1-1).

**6.3 New: depth/parameter sweep (Phase 1)**
1. A researcher runs `quantum/sweep.py` across a range of `p` and warm-start configurations on case14.
2. The sweep reports gap-to-optimal and wall-clock as a function of `p`, directly testing whether this project's own numbers start matching the literature's `p≥4`–`6` crossover (§5.1, §5.2).

**6.4 New: scaled and noisy run (Phase 2)**
1. A researcher runs QAOA on case30 via a tensor-network simulator or the sequential qubit-bounded approach, with the depolarizing + readout noise model switched on.
2. The result reports gap-under-noise at 30 qubits, the first data point this project will have beyond case14.

**6.5 New: hardware run (Phase 2, stretch)**
1. Once case30 is viable on a simulator, a researcher submits the same circuit to a real trapped-ion or superconducting backend.
2. The result is explicitly labeled as hardware-measured, not simulated, and compared against the simulator number for the same configuration.

**6.6 New: watching the quantum-advantage question live (Phase 1)**
1. At a demo (or any local run), someone opens the Streamlit app's live view and starts a benchmark or depth sweep from the UI, or simply leaves the view open while someone else runs one from the CLI.
2. As each method/seed/depth finishes, the view's charts (gap-to-optimal vs. method, gap-to-optimal vs. depth `p`, wall-clock vs. method) update in place — no page reload, no waiting for the whole sweep to finish to see the first point.
3. One verdict panel, computed live from §3's definition of advantage against whatever results exist so far, always reads one of: *not enough data yet / no advantage found / accuracy edge found / speed edge found* — never a placeholder, and never silently stale once new results land.

---

## 7. Functional requirements

Areas: COST = cost function/contract, GRID = grid loading, CLS = classical baselines, QAOA = quantum solver, BENCH = benchmark harness, APP = CLI/Streamlit, DOC = documentation.

| ID | Requirement | Phase | Area |
|---|---|---|---|
| FR-01…07 | *(existing, see §4.2)* — shared `cost()`, grid loader (case14/case30), four classical heuristics, QAOA solver + noise model, benchmark harness + sweep, CLI + Streamlit app, test suite. | Shipped | — |
| FR-08 | Spectral (Fiedler) and Kernighan-Lin baselines become balance-aware — either by changing their objective or by adding a post-hoc balancing pass — so every method in the comparison table is scored on the identical `cost()` function. | Phase 1 | CLS |
| FR-09 | `quantum/sweep.py` sweeps QAOA depth `p` from 1 through at least 6 on case14, with both random and warm-started parameter initialization, and budgets above 1,000 shots, reporting gap-to-optimal and wall-clock per configuration. | Phase 1 | QAOA/BENCH |
| FR-10 | QAOA's classical optimizer loop supports CVaR-based evaluation (optimizing the tail of the cost distribution) as an alternative to mean-energy optimization, selectable per run. | Phase 1 | QAOA |
| FR-11 | The benchmark harness's standard run includes a noise-model pass (using the existing depolarizing + readout model) alongside the noiseless pass, and reports both gap numbers side by side. | Phase 2 | QAOA/BENCH |
| FR-12 | QAOA runs successfully on case30 (30 qubits) via a tensor-network simulator or a qubit-bounded sequential approach, passing the same contract tests the classical heuristics already pass on case30. | Phase 2 | QAOA |
| FR-13 | After every benchmark run that changes `p`, budget, grid size, or noise setting, the harness (or a companion script) checks the result against §12's gate definitions and reports which gates pass/fail — not just raw numbers. | Phase 1 | BENCH |
| FR-14 | A documented procedure exists for submitting the case30 (or best-available) circuit to a real quantum backend and labeling the resulting data point as hardware-measured. | Phase 2, stretch | QAOA |
| FR-15 | The Streamlit app gains a "Live" view that can either trigger a benchmark/sweep run itself or tail `results/` for a run already in progress (e.g. started from the CLI), and renders results as they land rather than only after the run completes. | Phase 1 | APP |
| FR-16 | The Live view plots gap-to-optimal vs. circuit depth `p` for QAOA alongside each classical baseline's gap as a flat reference line, updating as each depth in the FR-09 sweep finishes — this is the chart that would show the literature's `p≥4`–`6` crossover (§5.1) if it reproduces here. | Phase 1 | APP |
| FR-17 | The Live view's charts update within NFR-07's latency bound of a new result file appearing under `results/`, whether that file was written by the app's own run or by a separate CLI/sweep process — no manual refresh required. | Phase 1 | APP |
| FR-18 | A single, always-visible verdict indicator renders one of *not enough data yet / no advantage found / accuracy edge found / speed edge found*, computed by calling FR-13's gate-checking logic against whatever results exist at render time — the indicator is a thin UI wrapper around that logic, never a second implementation of §3's advantage definition. | Phase 1 | APP |

---

## 8. Non-functional requirements

All of these are targets; measure them.

| ID | Requirement |
|---|---|
| NFR-01 | No method is ever scored against a different objective than any other method in the same comparison table (enforced by FR-08 once it lands) — this is the one regression that would silently invalidate every number in §4.3/§12. |
| NFR-02 | Every benchmark run is reproducible from its seed: same method + grid + seed + budget + `p` reproduces the same gap to within simulator floating-point tolerance. |
| NFR-03 | The full `pytest` suite passes before every merge. There is no CI yet, so whoever merges runs it; a change to `cost()`, grid loading, or the QAOA Hamiltonian construction is expected to require updating tests, not just passing the ones that already exist. |
| NFR-04 | Any wall-clock number reported for QAOA states explicitly whether it is simulator or hardware time — never presented as if one predicts the other (per §5.2's finding that simulator wall-clock does not predict hardware wall-clock). |
| NFR-05 | Any "QAOA beats/matches classical" claim written into `docs/`, a PR, or a Jira ticket cites the specific run (method, grid, seed count, `p`, budget, noise on/off) that supports it — no claim ships without a reproducible number behind it. |
| NFR-06 | Noise-model runs (FR-11) report the same metrics (gap, cost, wall-clock) as noiseless runs, so the two are directly comparable in the same table. |
| NFR-07 | The Live view (FR-15…18) reflects a new result file under `results/` within 2 seconds of it being written, and never shows a chart or verdict that silently predates the latest available result. |
| NFR-08 | The Live view's verdict indicator (FR-18) shows "not enough data yet" rather than guessing when fewer than the ≥5 seeds §3 requires are available — it never renders *accuracy edge found* or *speed edge found* off an underpowered sample. |

---

## 9. Data / cost-function contract

Builds on the shapes already implicit in `baselines/cost.py`, `grid/loader.py`, and `results/*.json`; this section makes them explicit so a change to any of them is a visible contract change, not a silent one.

### 9.1 Cost function contract

```python
cost(problem: dict, split: list[int]) -> float
```
- `problem`: what `grid/loader.py`'s `load_grid()` returns: `n_buses`, `bus_loads`, `edges`, `line_weights` and `lam`.
- `split`: one value per bus, `+1` or `-1`, for the two zones. Anything else raises `ValueError`.
- Returns: the total weight of the lines that cross zones, plus `lam * (load in zone +1 − load in zone −1) ** 2`.
- **Every method — classical or quantum — must be scored by calling this function, not a reimplementation of it.** A method that computes its own notion of "good" (e.g., min-cut only) and is then compared on this table is the FR-08 bug, not a second valid metric.

### 9.2 Result record (persisted under `results/`)

```json
{
  "method": "qaoa",
  "grid": "case14",
  "seed": 42,
  "depth": 1,
  "budget": 1000,
  "noise": false,
  "cost": 161.2,
  "gap_to_optimal": 0.202,
  "wall_clock_seconds": 29.1,
  "timestamp": "2026-11-24T00:50:50Z"
}
```
- `method`: one of `random | spectral | kernighan_lin | annealing | qaoa`.
- `depth`: QAOA circuit depth `p`; `null`/omitted for classical methods.
- `noise`: whether the depolarizing + readout noise model was active (FR-11 adds this field going forward; existing result files predate it and are noiseless by convention).
- `wall_clock_seconds`: simulator time unless a future hardware-run field (FR-14) marks it otherwise — see NFR-04.

### 9.3 Sweep record (depth/budget sweep, `quantum/sweep.py`)

```json
{
  "grid": "case14",
  "sweep_over": "depth",
  "values": [1, 2, 3, 4, 5, 6],
  "warm_start": false,
  "results": [{"depth": 1, "gap_to_optimal": 0.202, "wall_clock_seconds": 29.1}, "..."]
}
```

---

## 10. CLI / API contract additions (summary)

Full detail goes in `docs/` as each ships.

| Interface | Purpose | Lands with |
|---|---|---|
| `scripts/run_experiment.py --method spectral` | Spectral is balance-aware by default; there is no separate flag | FR-08 |
| `scripts/run_experiment.py --with-noise` | Runs each QAOA step noiseless and then noisy, and saves both | FR-11 |
| `scripts/run_hardware.py` | Samples a saved case14 QAOA run on a real or simulated device | FR-14 |
| `quantum/sweep.py --depths 1-6 --warm-start` | Depth/warm-start sweep on case14 | FR-09 |
| `quantum/qaoa.py qaoa_split(..., objective="cvar")` | CVaR-based optimization as an alternative to mean-energy | FR-10 |
| `baselines/benchmark.py --with-noise` | Run the standard benchmark with the noise model active, reporting both noiseless and noisy gaps | FR-11 |
| `grid/loader.py load_grid("case30")` + QAOA support | QAOA runnable on case30 | FR-12 |
| `baselines/benchmark.py --check-gates` | Reports which §12 gates the latest run results pass/fail | FR-13 |
| `streamlit run app/main.py` → "Live" tab | Live-updating comparison charts + verdict indicator, either driving a run or tailing `results/` | FR-15, FR-16, FR-18 |

Every existing CLI flag and function signature in §4.2 keeps working unchanged (NFR-01) as these land.

---

## 11. Risks

| Risk | Mitigation |
|---|---|
| The core bet may not pay off at any qubit count reachable in this project's lifetime. §5's literature review suggests this is a real possibility, not just a local engineering gap. | The PRD commits to measuring and reporting this honestly (§3, §12) rather than chasing a predetermined "QAOA wins" narrative; a negative result, well-measured, is still the project's deliverable (see §4.3's closing line, carried from v1.0). |
| Fixing the balance-unaware classical baselines (FR-08) could make classical heuristics look *better*, not worse, widening QAOA's gap rather than closing it. | This is the correct outcome if true — §3 explicitly defines advantage against *fixed* baselines precisely so a flattering comparison against broken baselines never ships again. |
| Noise-model integration (FR-11) could show QAOA's noiseless numbers were already overstating its prospects, per §5.3's exponential noise-tolerance finding. | Report both numbers side by side (NFR-06) rather than leading with the noiseless one; this is exactly the gap between simulator and hardware reality §1 and §5.2 warn about. |
| Scaling to case30 (FR-12) may hit a genuine simulator wall (memory/time) before it hits a scientifically interesting result. | SPLIT-Q's qubit-bounded sequential approach and tensor-network simulators are the literature-identified paths around a full 30-qubit statevector (§5.4); fall back to reporting "not yet reachable on available hardware" rather than forcing a misleading shortcut. |
| A future contributor adds a flattering QAOA number without citing a reproducible run, drifting the project back toward marketing rather than measurement. | NFR-05 and §3's citation-discipline rule exist specifically to catch this in review. |
| The live dashboard (FR-15…18) becomes the most-seen artifact of this project (it's what a demo audience actually watches) and ends up more polished-looking than the evidence behind it — a slick chart can imply more certainty than §5's literature review supports. | FR-18/NFR-08 force the verdict indicator through the same gate-checking logic as every other claim in this PRD; no separate, friendlier "demo-mode" number is allowed to exist. |

---

## 12. Roadmap and gates

Phases move when gates pass, not on a calendar.

### Phase 1 — Fair baseline, deeper circuit, same grid size
- FR-08 (balance-aware classical baselines), FR-09 (depth/warm-start sweep), FR-10 (CVaR objective), FR-13 (automated gate-checking).
- **Gate P1-1 (fairness):** every method in the comparison table is scored by an identical call to `cost()`; spectral and Kernighan-Lin no longer land >100x off optimal purely from objective mismatch.
- **Gate P1-2 (accuracy, literature-informed):** QAOA's mean gap-to-optimal on case14 is measured at `p=1,2,3,4,5,6` with warm starts; if the literature's crossover (§5.1: QAOA passes GW-level performance around `p≥4`) reproduces here, that's the first accuracy-advantage evidence this project will have produced. If it doesn't reproduce by `p=6`, report that plainly as a local non-replication, not a bug to hide.
- **Gate P1-3 (speed, honest framing):** QAOA wall-clock at the best-performing depth from P1-2 is reported alongside every classical method's wall-clock, explicitly labeled as simulator time (NFR-04) — no speed-advantage claim is made from this gate; simulator time cannot support one (§5.2).
- **Gate P1-4 (visualization):** the Live view (FR-15…18) renders the P1-2 depth sweep's gap-to-optimal-vs-`p` chart updating in real time as it runs, and its verdict indicator matches whatever §3-defined verdict Gate P1-2/P1-3 actually reached — demonstrated live, not from a screenshot of a finished run.

### Phase 2 — Scale and noise-realism
- FR-11 (noise model in the standard run), FR-12 (case30 support), FR-14 (hardware-run procedure, stretch).
- **Gate P2-1 (noise realism):** the standard benchmark report includes gap-under-noise for QAOA at its best Phase 1 configuration, not just the noiseless number.
- **Gate P2-2 (scale):** QAOA produces a valid, tested split on case30, matching the correctness bar the classical heuristics already clear there.
- **Gate P2-3 (the actual advantage question, re-asked at scale):** with FR-08's fair baselines, FR-09/10's best depth/objective configuration, and FR-11's noise model all in place, re-run the full comparison on case30. This is the first run in the project's history configured to actually match the conditions under which the literature (§5.5) says a favorable result might appear — report the verdict (not yet / accuracy edge / speed edge / neither) in §4.3, updated.
- **Gate P2-4 (hardware, stretch):** one real-hardware run reproduces (or fails to reproduce) the best simulator configuration's result, explicitly labeled as hardware-measured (FR-14, NFR-04).

---

## 13. Ownership

Based on this repository's actual commit history by area.

| Person | Primary area |
|---|---|
| **Sharib Masum** | Overall direction, docs/PRD, cost function, cross-cutting work across `grid/`, `baselines/`, `quantum/`, `app/` |
| **Ettore Woods** | Classical baselines and grid loading (`baselines/`, `grid/`) |
| **Osman Mohammed Idris** | Quantum solver (`quantum/`) |
| **daliasal** | App/Streamlit and grid/baseline integration (`app/`, `grid/`, `baselines/`) |
| **kavintalwar-sudo** | Grid and quantum integration (`grid/`, `quantum/`) |
| **leoliCYL** | App, quantum, and the experiment CLI (`app/`, `quantum/`, `scripts/`) |

Phase 1's fairness fix (FR-08) and depth sweep (FR-09) sit naturally with whoever owns `baselines/` and `quantum/` respectively; Phase 2's noise-model wiring (FR-11) and case30 scaling (FR-12) are quantum-side work. The live dashboard (FR-15…18) sits with whoever owns `app/`; its one unavoidable cross-person link is that its verdict indicator (FR-18) calls the same gate-checking logic FR-13 builds, so that logic should land before the indicator is wired up. Full ticket-level ownership, the two active sprints, and that one dependency's link are tracked in [docs/JIRA.md](JIRA.md), not duplicated here. Sharib Masum's work above (direction, docs/PRD, cross-cutting) sits outside the two sprints (JIRA.md §6). Anyone picking up a ticket outside their usual area should flag it rather than silently expanding scope, per the working rules below.

---

## 14. Documentation that must exist alongside the code

This PRD says *what* to build and *why* (§1, §5). It is not where "how a feature actually works" belongs — that goes in its own doc in `docs/`, next to [docs/setup.md](setup.md), so the next person (or agent) doesn't have to re-derive it from the code or from this PRD's literature review. Every Phase 1/2 feature area gets its own file, written in the same PR as the code:

| Doc | Covers | Written when |
|---|---|---|
| `docs/setup.md` | Environment setup | Exists |
| `docs/cost-function.md` | The exact `cost()` definition, what "balance-aware" means for FR-08, and why no method may bypass it | FR-08 |
| `docs/qaoa-sweep.md` | How the depth/warm-start sweep works, and how its results map onto §12's gates | FR-09 |
| `docs/noise-model.md` | What the depolarizing + readout model actually simulates, and how gap-under-noise is computed and reported | FR-11 |
| `docs/scaling-case30.md` | How case30 QAOA runs (tensor-network or sequential qubit-bounded), and what broke or didn't scaling up from case14 | FR-12 |
| `docs/hardware-run.md` | The procedure for submitting to a real backend and labeling the result | FR-14 |
| `docs/dashboard.md` | How the Live view watches `results/`, how its charts and verdict indicator are computed, and the 2-second refresh contract (NFR-07) | FR-15 |
| `docs/gate-checking.md` | How `--check-gates` and `verdict()` decide each §12 gate and §3's verdict | FR-13 |
| `docs/demo-script.md` | What to run and say at the Tech Summit | Gate P1-4 |

`docs/cost-function.md` (branch `feat/quan-27-fairness-regression-test`) and `docs/qaoa-sweep.md` ([PR #39](https://github.com/sharibmasum/QuantumGrid/pull/39)) are written but not merged yet, as of 2026-12-25.

If a new feature area isn't on this list by the time it ships, that's a gap in the PR, not something to leave for later.

---

## 15. Agent working rules

- Read §5 before writing or editing any sentence that says QAOA "beats," "matches," or "falls short of" a classical method — cite the specific source and specify worst-case vs. average-case vs. single-instance, per §3's citation-discipline rule.
- **The cost function is sacred.** Any change to `baselines/cost.py` or to what feeds it (grid loading, graph weights) invalidates every number in §4.3 and every gate in §12 — flag this loudly to the user rather than editing it incidentally as part of an unrelated task.
- Don't ship an accuracy or speed "advantage" claim that doesn't meet §3's definition (fair baseline, equal budget, ≥5 seeds, or an explicit wall-clock caveat for simulator time). If a run looks favorable but doesn't meet that bar, report the number and say so.
- Phase 1 (FR-08 fairness fix) blocks any new accuracy claim involving spectral or Kernighan-Lin — don't build on top of baselines known to be scored unfairly.
- **Be self-documenting.** Every PR that adds or changes a core function creates or updates the matching doc in §14 in the same PR — not a follow-up ticket.
- Don't add speculative features ahead of the phase they belong to (§2's non-goals exist for this reason) — this is a benchmark rig, not a product, and scope creep away from "is there an advantage" is the main way that mission drifts.
- Reproducibility is non-negotiable: any new method or configuration takes a seed and persists its result under `results/` following §9.2's shape.

---

## 16. References

**Accuracy / approximation ratio**
- [Performance of the Quantum Approximate Optimization Algorithm on the Maximum Cut Problem](https://arxiv.org/pdf/1811.08419)
- [MAXCUT QAOA performance guarantees for p>1](https://arxiv.org/pdf/2010.11209)
- [Missing Puzzle Pieces in the Performance Landscape of the Quantum Approximate Optimization Algorithm](https://quantum-journal.org/papers/q-2025-10-22-1892/)
- [Warm-Started QAOA with Custom Mixers Provably Converges and Computationally Beats Goemans-Williamson's Max-Cut at Low Circuit Depths](https://arxiv.org/pdf/2112.11354)
- [Per-Shot Evaluation of QAOA on Max-Cut: A Black-Box Implementation Comparison with Goemans-Williamson](https://arxiv.org/pdf/2604.08367)
- [Benchmarking Quantum Heuristics](https://arxiv.org/pdf/2505.24191)

**Speed / scaling / noise**
- [Sampling frequency thresholds for the quantum advantage of QAOA](https://www.nature.com/articles/s41534-023-00718-4)
- [Scaling QAOA: transferring optimal adiabatic schedules from small-scale to large-scale variational circuits](https://arxiv.org/pdf/2602.14986)
- [The Quest for Quantum Advantage in Combinatorial Optimization: End-to-end Benchmarking of Quantum Solvers vs. Multi-core Classical Solvers](https://arxiv.org/pdf/2603.13607)
- [Towards a Linear-Ramp QAOA protocol: Evidence of a scaling advantage in solving some combinatorial optimization problems](https://www.nature.com/articles/s41534-025-01082-1)
- [Quantum advantage reassessed: more realistic benchmarks for quantum algorithms](https://www.eurekalert.org/news-releases/1139958)
- [Noise threshold / barren-plateau study, Physical Review A](https://journals.aps.org/pra/abstract/10.1103/rgyh-8xw8)
- [Beyond QAOA: A Review of AI and Quantum Computing for Adaptive Combinatorial Optimization](https://arxiv.org/pdf/2610.11759)

**Grid / power-system partitioning**
- [REGRID-QAOA: A Resource-Efficient Hybrid QAOA Framework for Physics-Constrained Power System Islanding](https://arxiv.org/pdf/2606.15083)
- [SPLIT-Q: A Scalable Sequential Quantum Computing Framework for Coherent Controlled Islanding](https://arxiv.org/pdf/2608.12711)
- [Scaling Quantum Optimization to the Thousand-Qubit Scale with Distributed Quantum Sampling](https://arxiv.org/pdf/2610.10772)
- [Quantum Annealing based Power Grid Partitioning for Parallel Simulation](https://arxiv.org/pdf/2408.04097)
- [Quantum Computing in Next-Gen Smart Grid Operations: A Comprehensive Review](https://arxiv.org/pdf/2609.18847)
- [Graph Partitioning using Quantum Annealing on the D-Wave System](https://arxiv.org/pdf/1705.03082)
- [E.ON/LMU grid community-detection partitioning study](https://www.arxiv.org/pdf/2407.06773)
- [TNO/E.ON D-Wave hybrid vs. classical power-network partitioning](https://web3.arxiv.org/pdf/2212.01625)
- [Jülich: QUBO embedding limits for grid partitioning on D-Wave QPUs, PESGM 2026](https://index.mirasmart.com/PESGM2026/PDFfiles/PESGM2026-000553.pdf)

**Project's own record**
- Repository history, `results/*.json`, and `tests/` for all "today" figures in §4.
