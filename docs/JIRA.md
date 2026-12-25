# JIRA.md: Ticket brief for the Jira agent

Companion to **PRD.md** (v2.2). PRD.md is the source of truth for *what* we build and *why* (including §5's quantum-advantage literature review). This file lists *who does what* and *how to set up*. Every ticket links back to PRD sections, written as §N.

**Status: created in Jira project `QUAN` on 2026-11-26. This file was last checked against the code and pull requests on 2026-12-25 (§4.6), but not against Jira itself,** so ticket statuses there may lag. This file is now the readable mirror of that state, not a to-do list for a Jira agent to execute from scratch — if you change scope, change it in both places in the same PR/session (§0 step 7 covers how).

---

## 0. Instructions for the Jira agent

Use this section when there is new work to add or existing work to change — the initial creation pass is done.

1. **Connect.** Use the Atlassian connector; the site/project is **`QUAN`** (cloudId `4490dde8-dc85-476f-a7ed-9fd95409134d`). If `QUAN` doesn't exist or you can't write to it, stop and ask the human. Don't create a project.
2. **Find the people.** Account IDs are already known for **Ettore Woods, Osman Mohammed Idris, daliasal (Dalia Salamah), kavintalwar-sudo (kavintalwar), leoliCYL (leoli.cyl)** — look them up again only if a new person joins. Never guess an assignee.
3. **Avoid duplicates.** Before creating any issue, search `project = QUAN AND summary ~ "<Ref>"` (for example `"EW-01"`). If it exists, skip it and record the existing key.
4. **New epics** go in first (§3), then every new ticket in §5 as a **Task** whose parent is its epic.
   - Summary: `<Ref> · <Title>`, for example `EW-01 · Balance-aware spectral baseline`.
   - Assignee: the ticket's owner.
   - Labels: the area label, `phase-1`/`phase-2`/`stretch`, and any `gate-*` listed. (This project's Task/Epic issue types have no `priority` field configured — don't try to set one.)
   - Story points (`Story point estimate`, `customfield_10016`): S = 2, M = 3, L = 5.
   - Description: use the template below.
5. **Sprint assignment.** Two sprints already exist on board `QUAN board` (board id `2`): **Sprint 1 — Fairness, sweep & dashboard core** (sprint id `48`) and **Sprint 2 — Noise, scale & hardware stretch** (sprint id `49`), both `future` state. §4.5 has the current membership. A new ticket's sprint is chosen for staffing balance (every person represented in every sprint it's relevant to), which can differ from its `phase-*` label — see §4.5's note on why.
6. **Link dependencies.** After every issue exists, add an **"is blocked by"** link for each ID in a ticket's *Blocked by* list. *Soft deps* go in the description only; don't link them. The one hard cross-person link already created is **LC-01 blocks DS-04** — don't duplicate it.
7. **Keep status in step with the pull request.** New tickets start in **To Do**. Move a ticket to **In Progress** when its branch starts, **In Review** when its PR opens, and **Done** when the PR merges. Don't change anyone else's ticket without being asked.
8. **Report back.** Finish with a table of Ref → Jira key → assignee → sprint, plus any failures.

**Description template**

```
Ref: <Ref>  ·  PRD: <sections>  ·  Size: <S|M|L>
Soft deps: <refs or "none">

<Description paragraph(s) from this file>

Acceptance criteria
- [ ] ...

Setup: see JIRA.md §2 (<subsection>) if relevant.
```

---

## 1. Team and areas

Matches this repo's own commit history (PRD §13). Five people write code, each owning one area end to end wherever possible, so everyone can work in parallel.

| Person | Area | Area label |
|---|---|---|
| **Ettore Woods** | Classical baselines + grid loading — fairness fix, case30 correctness | `area-baselines` |
| **Osman Mohammed Idris** | Quantum solver — depth/warm-start sweep, CVaR objective | `area-quantum` |
| **daliasal** | App/Streamlit — the live quantum-advantage dashboard | `area-app` |
| **kavintalwar-sudo** | Grid + quantum integration — noise model wiring, case30 scaling | `area-scaling` |
| **leoliCYL** | App/scripts/CLI — gate-checking logic, run orchestration, hardware-run doc | `area-tooling` |

**Sharib Masum's** PRD, docs, backlog and demo work sits outside the two sprints. See §6 for its tickets.

---

## 2. Setup guide

The setup tickets point here.

### 2.1 Accounts

| Account | Who | Purpose | Notes |
|---|---|---|---|
| GitHub (`QuantumGrid` repo) | All | Code | Already exists; everyone has push access |
| Jira `QUAN` | All | Tasks | Already exists (ticket keys already in use, e.g. `QUAN-18`) |
| Local Python env (`requirements.txt`) | All | Qiskit/Aer, pandapower, SciPy, Streamlit | No external account needed — everything runs on a classical simulator today |
| A quantum cloud provider account (IBM Quantum, IonQ, or similar) | Whoever picks this up (procurement/access only — no code) | Hardware run, FR-14, stretch | Pick one provider, get it working for `kavintalwar-sudo`/`leoliCYL` before LC-04 starts; **do not** wait on this to start Phase 1 or 2 |

### 2.2 Local machine (everyone writing code)

- Clone the repo, then:
  ```bash
  python -m venv .venv && source .venv/bin/activate
  pip install -r requirements.txt
  ```
- Run `pytest` once before touching anything — every test should already pass.
- Read [CLAUDE.md](../CLAUDE.md) for the repo layout (`grid/`, `baselines/`, `quantum/`, `app/`, `scripts/`) before adding new files.
- **The cost function is sacred** (CLAUDE.md, PRD §3): if your ticket touches `baselines/cost.py` or anything that feeds it, flag it loudly before merging — it invalidates every number in PRD §4.3.

### 2.3 Dependencies

Neither planned addition was needed: the dashboard polls `results/` instead of using `watchdog`, and case30 uses the sequential approach instead of a tensor-network simulator. Hardware runs have their own environment, `requirements-hardware.txt` ([hardware-run.md](hardware-run.md)).

### 2.4 Read before building

- **Everyone writing code:** [docs/PRD.md](PRD.md) in full, especially §3 (locked decisions — what "advantage" means here), §5 (the literature review your ticket's acceptance criteria are grounded in), §7 (functional requirements), and §14 (the doc your feature needs).
- **Ettore:** PRD §3's "classical baselines must be fixed first" row — no Phase 2 accuracy claim ships until EW-01/02 land.
- **daliasal and leoliCYL:** PRD §6.6 and §7 FR-15…18 before starting any dashboard ticket — know that DS-04 (verdict indicator) is the one ticket in this whole plan waiting on someone else's work (LC-01), so don't start it early by accident. Sprint placement already enforces the right order (§4.5) — don't start DS-04 just because Sprint 2 has opened if LC-01 (Sprint 1) somehow hasn't landed yet.

---

## 3. Epics

| Epic ref | Jira key | Name | Owner(s) | PRD refs |
|---|---|---|---|---|
| EP-0 | QUAN-19 | Fair classical baselines | Ettore Woods | FR-08, Gate P1-1 |
| EP-1 | QUAN-20 | Depth/warm-start sweep & CVaR | Osman Mohammed Idris | FR-09, FR-10, Gate P1-2 |
| EP-2 | QUAN-21 | Live quantum-advantage dashboard | daliasal, leoliCYL | FR-15, FR-16, FR-17, FR-18, Gate P1-4 |
| EP-3 | QUAN-22 | Noise realism & case30 scaling | kavintalwar-sudo | FR-11, FR-12, Gate P2-1, Gate P2-2, Gate P2-3 |
| EP-4 | QUAN-23 | Gate-checking, orchestration & hardware run | leoliCYL | FR-13, FR-14, Gate P1-3, Gate P2-4 |

Epic description: "See PRD.md. Tickets under this epic: `<refs>`."

Epic EP-5, "PRD, literature review & demo" (QUAN-24), sits outside this plan; see §6.

## 4. Gates

Gates are tracked as labels. A gate passes when every ticket carrying its label is Done and the check below is met (PRD §12).

| Label | Pass condition |
|---|---|
| `gate-p1-1` | Every method in the comparison table is scored by an identical call to `cost()`; spectral and Kernighan-Lin no longer land >100x off optimal purely from objective mismatch |
| `gate-p1-2` | QAOA's mean gap-to-optimal on case14 is measured at `p=1..6` with warm starts, and the result (reproduces the literature's crossover, or doesn't) is reported plainly in PRD §4.3 |
| `gate-p1-3` | QAOA wall-clock at its best Phase-1 depth is reported alongside every classical method's, explicitly labeled as simulator time |
| `gate-p1-4` | The Live view renders the Gate P1-2 sweep updating in real time, with a verdict indicator matching Gate P1-2/P1-3's actual result |
| `gate-p2-1` | The standard benchmark report includes gap-under-noise for QAOA, not just the noiseless number |
| `gate-p2-2` | QAOA produces a valid, tested split on case30, matching the correctness bar the classical heuristics already clear there |
| `gate-p2-3` | The full comparison (fair baselines + best depth/objective + noise model) is re-run on case30 and the verdict in PRD §4.3 is updated |
| `gate-p2-4` | (stretch) One real-hardware run reproduces or fails to reproduce the best simulator configuration, labeled as hardware-measured |

### 4.5 Sprints

Two sprints on `QUAN board` (board id `2`), both `future` state as of 2026-11-26. Membership was chosen so **every one of the 5 devs has work in both sprints** — which means a few tickets' sprint placement doesn't match their `phase-*` label 1:1. That's intentional: the `phase-*` label still tracks the PRD roadmap's dependency ordering (§12); the sprint is the calendar/staffing grouping. Where they diverge, it's called out below.

**Sprint 1 — Fairness, sweep & dashboard core** (sprint id `48`, 2026-11-26 → 2026-12-10) — 11 tickets:

| Ticket | Jira key | Owner | Phase label | Note |
|---|---|---|---|---|
| EW-01 | QUAN-25 | Ettore Woods | phase-1 | — |
| EW-02 | QUAN-26 | Ettore Woods | phase-1 | — |
| OI-01 | QUAN-29 | Osman Idris | phase-1 | — |
| OI-02 | QUAN-30 | Osman Idris | phase-1 | — |
| DS-01 | QUAN-33 | Dalia Salamah | phase-1 | — |
| DS-02 | QUAN-34 | Dalia Salamah | phase-1 | — |
| DS-03 | QUAN-35 | Dalia Salamah | phase-1 | — |
| KT-01 | QUAN-38 | kavintalwar | phase-2 | Pulled into Sprint 1 so kavintalwar isn't idle there — no deps, safe to start early |
| KT-02 | QUAN-39 | kavintalwar | phase-2 | Same reason as KT-01 — no deps |
| LC-01 | QUAN-42 | leoli.cyl | phase-1 | Blocks DS-04 (Sprint 2) — landing it in Sprint 1 is what makes that ordering work |
| LC-03 | QUAN-44 | leoli.cyl | phase-1 | — |

**Sprint 2 — Noise, scale & hardware stretch** (sprint id `49`, 2026-12-10 → 2026-12-24) — 10 tickets:

| Ticket | Jira key | Owner | Phase label | Note |
|---|---|---|---|---|
| EW-03 | QUAN-27 | Ettore Woods | phase-1 | Moved to Sprint 2 for balance — depends only on EW-01/02, both Sprint 1, so order still holds |
| EW-04 | QUAN-28 | Ettore Woods | phase-2 | — |
| OI-03 | QUAN-31 | Osman Idris | phase-1 | Moved to Sprint 2 for balance — independent of OI-01/02, no ordering issue |
| OI-04 | QUAN-32 | Osman Idris | phase-1 | Moved to Sprint 2 for balance — depends on OI-01/02, both Sprint 1, order still holds |
| DS-04 | QUAN-36 | Dalia Salamah | phase-1 | Moved to Sprint 2 — its hard blocker LC-01 is Sprint 1, so this *improves* dependency ordering versus both being in the same sprint |
| DS-05 | QUAN-37 | Dalia Salamah | phase-2 | Its soft dep KT-01 is now Sprint 1, so the data it needs exists before Sprint 2 starts |
| KT-03 | QUAN-40 | kavintalwar | phase-2 | Depends on KT-02 (Sprint 1) — order holds |
| KT-04 | QUAN-41 | kavintalwar | phase-2 | Depends on KT-02/KT-03 (same sprint, same-person sequencing) and soft-deps EW-04 (same sprint) |
| LC-02 | QUAN-43 | leoli.cyl | phase-1 | Moved to Sprint 2 for balance — depends on LC-01 (Sprint 1), order holds |
| LC-04 | QUAN-45 | leoli.cyl | phase-2, stretch | Depends on KT-02 (Sprint 1) — order holds |

---

### 4.6 Status on 2026-12-25

Checked against merged pull requests. Everything in §5 that isn't listed here is merged.

**Not merged yet**

| Ticket | Jira key | Owner | Where it is |
|---|---|---|---|
| EW-03 | QUAN-27 | Ettore Woods | Branch `feat/quan-27-fairness-regression-test`, no PR |
| EW-04 | QUAN-28 | Ettore Woods | Branch `feat/quan-28-case30-balance-test`, no PR. It contains EW-03 |
| OI-03 | QUAN-31 | Osman Mohammed Idris | [PR #38](https://github.com/sharibmasum/QuantumGrid/pull/38) |
| OI-04 | QUAN-32 | Osman Mohammed Idris | [PR #39](https://github.com/sharibmasum/QuantumGrid/pull/39) |
| SM-05 | QUAN-50 | Sharib Masum | Needs someone to create an IBM Quantum account (§2.1) |

**Bug-hunt tickets, created after this plan**

| Jira key | Bug | Fixed by |
|---|---|---|
| QUAN-51 | Dashboard crashed on Start benchmark and Start depth sweep | [PR #36](https://github.com/sharibmasum/QuantumGrid/pull/36). Its owner should check it, then close it |
| QUAN-52 | Budget and seed arguments weren't validated | [PR #37](https://github.com/sharibmasum/QuantumGrid/pull/37) |
| QUAN-53 | One stray run could flip Gate P1-1 | [PR #40](https://github.com/sharibmasum/QuantumGrid/pull/40) |
| QUAN-54 | `CLAUDE.md` and the PRD had an old test count | Marked Done without a change on `main`; fixed as part of QUAN-46 |
| QUAN-55 | Recent results showed "None" as a depth | [PR #42](https://github.com/sharibmasum/QuantumGrid/pull/42) |
| QUAN-56 | The live depth sweep stopped at p=3 | [PR #43](https://github.com/sharibmasum/QuantumGrid/pull/43) |

---

## 5. Tickets

Every ticket's **Blocked by** says exactly what it waits on. Plain refs (e.g. `EW-01`) are same-person, sequencing-only — expected, not a problem. The one ticket marked **⚠️ cross-person** is the only real dependency on someone else's work in this whole plan; it's also called out in §7. Jira key given in each heading.

### EP-0 · Fair classical baselines (QUAN-19)

#### EW-01 · Balance-aware spectral (Fiedler) baseline — QUAN-25
- **Owner:** Ettore Woods · **Phase 1** · **Sprint 1** · Size M · Labels: `area-baselines`, `phase-1`, `gate-p1-1` · Blocked by: none · PRD §7 FR-08, §3
- Make spectral bisection balance-aware — either incorporate the load-imbalance term into the split itself, or add a deterministic post-hoc balancing pass — so it's scored on the exact same `cost()` call as every other method.
- **Acceptance:**
  - [ ] Spectral's gap-to-optimal on case14 drops from the current 49,944% artifact to something in the same order of magnitude as the other methods.
  - [ ] Still calls `baselines/cost.py`'s `cost()` directly — no reimplementation.

#### EW-02 · Balance-aware Kernighan-Lin baseline — QUAN-26
- **Owner:** Ettore Woods · **Phase 1** · **Sprint 1** · Size M · Labels: `area-baselines`, `phase-1`, `gate-p1-1` · Blocked by: EW-01 (same fix pattern — do it second so it can reuse whatever balancing-pass helper EW-01 builds) · PRD §7 FR-08, §3
- Same fix as EW-01, applied to Kernighan-Lin.
- **Acceptance:**
  - [ ] Kernighan-Lin's gap-to-optimal on case14 drops from the current 14,327% artifact into the same order of magnitude as the other methods.

#### EW-03 · Fairness regression tests — QUAN-27
- **Owner:** Ettore Woods · **Phase 1** · **Sprint 2** · Size S · Labels: `area-baselines`, `phase-1`, `gate-p1-1` · Blocked by: EW-01, EW-02 (both Sprint 1) · PRD §8 NFR-01
- A test that fails loudly if any method in the comparison table is ever scored by something other than `baselines.cost.cost()` — this is the regression NFR-01 exists to prevent.
- **Acceptance:**
  - [ ] Test passes today (post EW-01/02) and is proven to fail if a method's scoring path is swapped out in a deliberate break-test.

#### EW-04 · Balance-aware baselines on case30 — QUAN-28
- **Owner:** Ettore Woods · **Phase 2** · **Sprint 2** · Size S · Labels: `area-baselines`, `phase-2`, `gate-p2-3` · Blocked by: EW-01, EW-02 (same-person sequencing, both Sprint 1) · PRD §7 FR-08, §12 Gate P2-3
- Confirm EW-01/02's balance-aware baselines pass the same correctness tests on case30 that the original (unfair) versions already pass, so Gate P2-3's case30 comparison has fair classical numbers to compare against.
- **Acceptance:**
  - [ ] Existing case30 correctness tests for spectral/Kernighan-Lin still pass with the balance-aware versions.

### EP-1 · Depth/warm-start sweep & CVaR (QUAN-20)

#### OI-01 · Depth sweep, p = 1 through 6 — QUAN-29
- **Owner:** Osman Mohammed Idris · **Phase 1** · **Sprint 1** · Size M · Labels: `area-quantum`, `phase-1`, `gate-p1-2` · Blocked by: none · PRD §7 FR-09
- Extend `quantum/sweep.py` to run QAOA at `p = 1..6` on case14 at budgets above 1,000, reporting gap-to-optimal and wall-clock per depth.
- **Acceptance:**
  - [ ] One sweep call produces a result row for every `p` from 1 to 6, each persisted per §9.3's record shape.

#### OI-02 · Warm-started parameter initialization — QUAN-30
- **Owner:** Osman Mohammed Idris · **Phase 1** · **Sprint 1** · Size M · Labels: `area-quantum`, `phase-1`, `gate-p1-2` · Blocked by: OI-01 · PRD §7 FR-09
- Add a warm-start option to the sweep (parameters initialized from the previous depth's optimized angles, per the literature's standard approach) as an alternative to random initialization.
- **Acceptance:**
  - [ ] `sweep.py --warm-start` produces a second, comparable set of results alongside the random-init baseline from OI-01.

#### OI-03 · CVaR objective for the QAOA optimizer — QUAN-31
- **Owner:** Osman Mohammed Idris · **Phase 1** · **Sprint 2** · Size M · Labels: `area-quantum`, `phase-1` · Blocked by: none (independent of OI-01/02 — different part of the optimizer loop) · PRD §7 FR-10
- Add CVaR-based evaluation (optimize the tail of the cost distribution, not the mean) as a selectable alternative to mean-energy optimization in `quantum/qaoa.py`.
- **Acceptance:**
  - [ ] `qaoa_split(..., objective="cvar")` runs end to end and is covered by a new test alongside the existing mean-energy path.

#### OI-04 · Depth-sweep write-up — QUAN-32
- **Owner:** Osman Mohammed Idris · **Phase 1** · **Sprint 2** · Size S · Labels: `area-quantum`, `phase-1`, `gate-p1-2` · Blocked by: OI-01, OI-02 (both Sprint 1) · PRD §14 (`docs/qaoa-sweep.md`)
- Write `docs/qaoa-sweep.md`: how the sweep works, what warm-starting changes, and — plainly — whether this project's own case14 numbers reproduce the literature's `p≥4`–`6` crossover (§5.1) or not.
- **Acceptance:**
  - [ ] Doc states the actual result (reproduces / doesn't reproduce), not just the mechanism.

### EP-2 · Live quantum-advantage dashboard (QUAN-21)

#### DS-01 · Live view scaffold in the Streamlit app — QUAN-33
- **Owner:** daliasal · **Phase 1** · **Sprint 1** · Size M · Labels: `area-app`, `phase-1`, `gate-p1-4` · Blocked by: none · PRD §7 FR-15
- A new "Live" tab in `app/main.py` that can trigger a benchmark/sweep run itself, with a basic in-progress indicator (which method/seed/depth is currently running).
- **Acceptance:**
  - [ ] Starting a run from the tab shows visible progress before the run completes — not just a spinner with no detail.

#### DS-02 · Depth-vs-gap live chart — QUAN-34
- **Owner:** daliasal · **Phase 1** · **Sprint 1** · Size M · Labels: `area-app`, `phase-1`, `gate-p1-4` · Blocked by: DS-01 · PRD §7 FR-16
- The chart that matters most for this project's central question: gap-to-optimal vs. `p` for QAOA, with each classical baseline's gap drawn as a flat reference line, updating as each depth from OI-01's sweep finishes.
- **Acceptance:**
  - [ ] Running OI-01's sweep with the Live tab open shows the QAOA line extend point by point, not all at once at the end.

#### DS-03 · Results auto-refresh (file-watch) — QUAN-35
- **Owner:** daliasal · **Phase 1** · **Sprint 1** · Size M · Labels: `area-app`, `phase-1`, `gate-p1-4` · Blocked by: DS-01 · PRD §7 FR-17, §8 NFR-07
- Wire the Live view to watch `results/` for new files (whether written by the app's own run or a separate CLI run) and refresh within 2 seconds, per NFR-07.
- **Acceptance:**
  - [ ] Running a sweep from the CLI in a separate terminal updates an already-open Live view within 2 seconds, no manual refresh.

#### DS-04 · Verdict indicator — QUAN-36
- **Owner:** daliasal · **Phase 1** · **Sprint 2** · Size S · Labels: `area-app`, `phase-1`, `gate-p1-4` · **Blocked by: LC-01 ⚠️ cross-person (Sprint 1 — the indicator calls LC-01's gate-checking logic, which lands first)** · PRD §7 FR-18, §8 NFR-08
- One always-visible panel rendering *not enough data yet / no advantage found / accuracy edge found / speed edge found*, computed by calling LC-01's `--check-gates` logic directly — never a second implementation of §3's advantage definition.
- **Acceptance:**
  - [ ] With fewer than 5 seeds available, the panel reads "not enough data yet," never a guess (NFR-08).
  - [ ] The panel's verdict always matches what `--check-gates` reports for the same result set.

#### DS-05 · Noise-aware dashboard view — QUAN-37
- **Owner:** daliasal · **Phase 2** · **Sprint 2** · Size M · Labels: `area-app`, `phase-2`, `gate-p2-1` · Soft dep: KT-01 (Sprint 1 — noise data exists before this sprint starts) · PRD §7 FR-11, §8 NFR-06
- Extend DS-02/DS-03's charts to show noiseless and noisy gap side by side, once KT-01 makes that data exist.
- **Acceptance:**
  - [ ] Both numbers render in the same chart for the same run, never only the noiseless one.

### EP-3 · Noise realism & case30 scaling (QUAN-22)

#### KT-01 · Wire the noise model into the standard benchmark run — QUAN-38
- **Owner:** kavintalwar-sudo · **Phase 2** · **Sprint 1** · Size M · Labels: `area-scaling`, `phase-2`, `gate-p2-1` · Blocked by: none · PRD §7 FR-11
- `baselines/benchmark.py --with-noise` runs the existing depolarizing + readout noise model alongside the noiseless pass and reports both gaps.
- **Acceptance:**
  - [ ] A single run produces both a noiseless and a noisy gap-to-optimal for the same seed/depth.

#### KT-02 · Case30 QAOA support — QUAN-39
- **Owner:** kavintalwar-sudo · **Phase 2** · **Sprint 1** · Size L · Labels: `area-scaling`, `phase-2`, `gate-p2-2` · Blocked by: none · PRD §7 FR-12
- Get QAOA running on case30 (30 qubits) via a tensor-network simulator or the qubit-bounded sequential approach from the SPLIT-Q literature (§5.4) — whichever proves more practical on available hardware.
- **Acceptance:**
  - [ ] QAOA produces a valid split on case30; if neither approach is practical on available hardware, that's reported plainly rather than forced.

#### KT-03 · Case30 correctness tests for QAOA — QUAN-40
- **Owner:** kavintalwar-sudo · **Phase 2** · **Sprint 2** · Size M · Labels: `area-scaling`, `phase-2`, `gate-p2-2` · Blocked by: KT-02 (Sprint 1) · PRD §8 NFR-03
- Tests matching the correctness bar the classical heuristics already clear on case30 (contract test, valid-partition test, reproducibility-from-seed test).
- **Acceptance:**
  - [ ] Case30 QAOA passes the same category of tests case30 classical methods already pass.

#### KT-04 · Full case30 re-run (Gate P2-3) — QUAN-41
- **Owner:** kavintalwar-sudo · **Phase 2** · **Sprint 2** · Size M · Labels: `area-scaling`, `phase-2`, `gate-p2-3` · Blocked by: KT-02, KT-03 (same-person sequencing); soft dep on EW-04, OI-02, KT-01 landing first so the comparison uses fair baselines, the best depth/objective, and the noise model · PRD §12 Gate P2-3
- Re-run the full method comparison on case30 with every Phase 1/2 improvement in place, and update PRD §4.3's verdict.
- **Acceptance:**
  - [ ] PRD §4.3 is updated with the case30 result and an explicit verdict (not yet / accuracy edge / speed edge / neither).

### EP-4 · Gate-checking, orchestration & hardware run (QUAN-23)

#### LC-01 · Gate-checking logic (`--check-gates`) — QUAN-42
- **Owner:** leoliCYL · **Phase 1** · **Sprint 1** · Size M · Labels: `area-tooling`, `phase-1`, `gate-p1-1`, `gate-p1-2`, `gate-p1-3` · Blocked by: none · PRD §7 FR-13
- A function (and CLI flag) that reads the latest result set and reports which of PRD §12's gates pass/fail, per §3's definition of advantage — this is the one piece of logic every other "is there an advantage" claim in this project (including DS-04's dashboard indicator) must call rather than reimplement.
- **DS-04 (Sprint 2) is ⚠️ blocked on this ticket** — the real Jira "is blocked by" link is already in place.
- **Acceptance:**
  - [ ] `baselines/benchmark.py --check-gates` prints a pass/fail line for every gate defined in PRD §12, given a result set.

#### LC-02 · Gate-checking tests — QUAN-43
- **Owner:** leoliCYL · **Phase 1** · **Sprint 2** · Size S · Labels: `area-tooling`, `phase-1` · Blocked by: LC-01 (Sprint 1) · PRD §8 NFR-08
- Tests proving the gate-checker correctly reports "not enough data" under 5 seeds, and correctly flags an unfair-baseline result set as not meeting Gate P1-1.
- **Acceptance:**
  - [ ] A deliberately underpowered (1-seed) result set is reported as not meeting any accuracy/speed gate.

#### LC-03 · CLI/dashboard run orchestration — QUAN-44
- **Owner:** leoliCYL · **Phase 1** · **Sprint 1** · Size S · Labels: `area-tooling`, `phase-1`, `gate-p1-4` · Blocked by: none · PRD §7 FR-15 (CLI side)
- Make `scripts/run_experiment.py` able to run a sweep as a sequence of discrete, individually-persisted steps (one result file per depth/seed as it finishes) rather than one batch write at the end — this is what makes DS-01/DS-03's live updates possible for a CLI-started run.
- **Acceptance:**
  - [ ] Running a sweep from the CLI produces incremental result files visible under `results/` before the whole sweep finishes.

#### LC-04 · Hardware-run submission procedure — QUAN-45
- **Owner:** leoliCYL · **Phase 2, stretch** · **Sprint 2** · Size M · Labels: `area-tooling`, `phase-2`, `stretch`, `gate-p2-4` · Blocked by: KT-02 (Sprint 1 — needs case30, or best-available, circuit to exist first) · PRD §7 FR-14
- The documented technical procedure for submitting a circuit to a real backend and labeling the result as hardware-measured, per NFR-04. Build against whichever provider sandbox is available first — not blocked on anyone sorting out provider access.
- **Acceptance:**
  - [ ] `docs/hardware-run.md` lets someone unfamiliar with the code submit a run and get a correctly-labeled result.

---

## 6. Summary by owner

| Owner | Sprint 1 | Sprint 2 |
|---|---|---|
| Ettore Woods | EW-01, EW-02 | EW-03, EW-04 |
| Osman Mohammed Idris | OI-01, OI-02 | OI-03, OI-04 |
| daliasal | DS-01, DS-02, DS-03 | DS-04, DS-05 |
| kavintalwar-sudo | KT-01, KT-02 | KT-03, KT-04 |
| leoliCYL | LC-01, LC-03 | LC-02, LC-04 |

Every dev has at least 2 tickets in each sprint — Sprint 1 totals 11 tickets, Sprint 2 totals 10. See §4.5 for the full table with Jira keys and why a few tickets' sprint placement differs from their `phase-*` label.

**Sharib Masum's tickets:** epic **EP-5 (QUAN-24)** and tasks **SM-01 to SM-05 (QUAN-46 to QUAN-50)** cover PRD, backlog, docs, demo and hardware access. They are in no sprint. Jira shows them unassigned.

**Critical path to Phase 2 start:** Sprint 1 covers almost all of Phase 1 plus KT-01/02 pulled forward from Phase 2 for staffing balance; the only cross-person link anywhere is LC-01 (Sprint 1) → DS-04 (Sprint 2), and it's already satisfied by sprint ordering. Gates P1-1 through P1-4 pass once each owner's Sprint 1 tickets relevant to them are Done; Sprint 2 closes out the remaining Phase 1 items (EW-03, OI-03/04, LC-02) alongside Phase 2 (EW-04, DS-04/05, KT-03/04, LC-04).

---

## 7. Cross-person dependency map (read this before starting Phase 2)

By design, almost every dependency in this plan is same-person sequencing (Ref waits on an earlier Ref from the same owner) — intentional, so nobody blocks on someone else's schedule. There is exactly **one** hard cross-person blocker, plus one soft one worth tracking:

| Blocked ticket | Owner | Waits on | Owner | Why | Kind |
|---|---|---|---|---|---|
| DS-04 (verdict indicator, Sprint 2) | daliasal | LC-01 (gate-checking logic, Sprint 1) | leoliCYL | The dashboard's verdict panel calls the same gate-check function every other advantage claim in this project uses — it can't exist before that function does | **Hard — linked in Jira** |
| DS-05 (noise-aware view, Sprint 2) | daliasal | KT-01 (noise wired into benchmark, Sprint 1) | kavintalwar-sudo | Nothing to chart until noisy results exist | Soft — not linked, but sprint order already satisfies it |

**Also soft, same-sprint:** KT-04 (Sprint 2) sequences after KT-02/KT-03 (self) and benefits from EW-04 and OI-02 having landed — EW-04 is also Sprint 2 (same-sprint ordering assumption), OI-02 is Sprint 1 (already done by the time Sprint 2 starts).

**Not a blocker at all:** LC-04 (hardware-run procedure, Sprint 2) can build against any available provider sandbox; whoever sorts out the project's actual provider account can do so in parallel, and they only need to agree before the actual Gate P2-4 run happens.

**Practical takeaway:** this plan has almost no cross-person waiting, and the two sprints are ordered so the one real dependency (LC-01 → DS-04) is satisfied by construction. If a ticket feels blocked on someone else and it isn't that one, something has drifted from this plan — check here before assuming a new dependency is real.
