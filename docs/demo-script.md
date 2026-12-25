# Tech Summit demo script

QUAN-49 · PRD §5.5, §6.6, Gate P1-4 · Dashboard reference: [dashboard.md](dashboard.md)

About 6 minutes. **The message: we built a fair test of whether a quantum algorithm beats classical
ones at splitting a power grid. On a small grid it does better per sample, but only with extra tuning
work, and on a bigger grid it loses. That is not a quantum advantage, and we can show you why.**

**The verdict panel will read `accuracy edge found`. Never read that out without the explanation next to
it.** The panel compares final samples on one grid. It doesn't count the tuning work or look at case30.

## Before the event

Do this on the machine you will present from.

**1. Set aside old results.** The verdict reads every file directly in `results/`.

```bash
mkdir -p results/before-demo
find results -maxdepth 1 -name '*.json' -exec mv {} results/before-demo/ \;
```

**2. Make the results the verdict will judge.** Allow 10 minutes.

```bash
OMP_NUM_THREADS=1 python scripts/run_experiment.py --all --depths 1-6 --seeds 0-19 --budget 2000
```

**3. Check the verdict.**

```bash
python baselines/benchmark.py --check-gates
```

It should end with `Verdict (case14): accuracy edge found: qaoa p=3`. If it says anything else, stop and
find out why before presenting. Result files made before 2026-12-25 are the likeliest cause: they
used badly scaled angles, and step 1 moves them away.

**4. Start the dashboard.** Keep `OMP_NUM_THREADS=1`; without it, runs can be much slower.

```bash
OMP_NUM_THREADS=1 python -m streamlit run app/main.py
```

**5. Set the sidebar:** Method *All methods*, QAOA depth 1, **Budget 1000**, Seed 42, *Include noisy
QAOA* **off**, Sweep depths 1–6, *Warm-start* on. The budget must not be 2000, so that live runs stay
out of the prepared results.

**6. Rehearse once from start to finish, then take screenshots** of the verdict, the finished
benchmark and the finished sweep. They are the fallback.

## Run of show

| Time | Do | Say |
|---|---|---|
| 0:00 | Show the verdict panel | "Power grids sometimes have to be split into two balanced halves. Quantum computers are often said to be good at this kind of problem. We tested that. This panel is what our code computes from the data: *accuracy edge found*. That sounds like a win. It isn't the whole story, and I'll show you why." |
| 1:00 | Click **Start benchmark** | "Five methods, one grid with 14 connection points, and the same scoring for all of them. Four are ordinary algorithms. The fifth, QAOA, is the quantum one, on a simulated quantum computer." |
| 2:00 | Scroll through the five zone maps | "The colours are the two halves. The gap is how far each answer is from the perfect one, which we can work out exactly at this size." |
| 2:45 | Click **Start depth sweep (1–6)** | "Research suggests QAOA gets better as the circuit gets deeper, from about four layers. Watch the black line. The dashed lines are the ordinary methods." |
| 4:00 | Point at the finished chart | "This is one run, so the line jumps around. That is why we don't judge from one run. Behind the verdict are 20 runs of every setting." |
| 5:00 | Back to the verdict panel | "Over those 20 runs, QAOA's best setting was 3.5% from perfect. Random guessing, with the same number of samples, was 8.3%. That is the edge. But QAOA also needed extra work to tune its circuit, and the panel doesn't count that. About 8,000 random guesses would match even our best-tuned circuit." |
| 5:30 | Close | "And on a grid twice the size, an ordinary method's cost was less than half of QAOA's. So we don't claim a quantum advantage. We'd rather show you exactly where it helps and where it doesn't." |

With the settings above, on one laptop that was also busy with other work, the benchmark took 3 seconds
and the depth sweep 30. Time both on your machine when you rehearse, and adjust the times above.

One live run can go either way. If QAOA beats a dashed line, say: "It won this round. One round isn't
evidence, and the verdict didn't move, because it needs at least five."

## The numbers you can say

Each is a mean from PRD §4.3, on a simulator without noise.

| Say | Exact | Run |
|---|---|---|
| "QAOA was 3.5% from perfect" | 3.5% | case14, p=3, random start, budget 2,000, 20 seeds |
| "Our best-tuned QAOA was 1.4% from perfect" | 1.4% | case14, p=5, warm start, budget 2,000, 100 seeds (1000–1099) |
| "Random guessing was about 8%" | 8.3% | case14, budget 2,000, 20 seeds |
| "About 8,000 random guesses would match that" | 1.4% | case14, calculated from the cost of every split |
| "On a grid twice the size, the best ordinary method's cost was less than half of QAOA's" | 30.98 against 66.42 | case30, spectral against QAOA p=1, budget 2,000, 20 seeds |

## Questions you will get

**So does quantum win?**
Not in a way we would claim. On the small grid QAOA gets closer with the same number of final samples, but
it needs tuning work that we don't count in that number. On the larger grid two ordinary methods clearly
beat it. Our literature review also found no proven practical advantage for this kind of problem at sizes
anyone can run today (PRD §5.5).

**Then why does the panel say "accuracy edge found"?**
It applies one simple check: a lower average cost for the same number of final samples, on this grid. Our
own rule for claiming an advantage is stricter. It needs an equal tuning budget and more than one grid
(PRD §3).

**What tuning work?**
The circuit has dials, called angles, that a computer adjusts first. Our best setting takes up to 500 of
those adjustment steps. On a real quantum computer each step would need many samples of its own.

**Didn't a paper show QAOA beating classical algorithms?**
Yes, on average over many random graphs, on a simpler problem, with four or more layers
([source](https://quantum-journal.org/papers/q-2025-10-22-1892/)). We tested up to six layers on two
standard test grids. Extra layers helped on the small one, but only when each run started from the
previous one's angles, and QAOA still lost on the larger one. Two grids can't confirm or disprove it.

**Is random guessing really that good?**
On this small grid, yes. There are 8,192 possible splits and we allow 2,000 tries. On the larger grid
random guessing is poor, and ordinary algorithms built for the job win clearly.

**Did QAOA beat random guessing on the larger grid?**
Yes, but mostly not because of the quantum part. There we solve the grid in pieces. When we replaced the
quantum circuit with coin flips and kept the pieces, we got most of the improvement. The circuit adds a
bit more, and it still loses clearly to ordinary methods ([scaling-case30.md](scaling-case30.md)).

**Is this a real quantum computer?**
No, a simulator. The steps for real hardware are written and rehearsed, but we haven't run it yet
([hardware-run.md](hardware-run.md)).

**Is it faster?**
Not on a simulator, and simulator time can't tell you how fast real hardware would be. We make no
speed claim either way.

**Why did the noisy version do better?** *(only if you turned noise on)*
Luck, most likely. We keep the best of many samples, and noise spreads the samples out, which makes it
more like random guessing ([noise-model.md](noise-model.md)).

## If something goes wrong

- **A run is slow:** keep talking over the progress messages. If it passes 90 seconds, switch to the
  screenshots.
- **The page crashes:** restart it with the command in step 4. Saved results and the verdict come back.
- **The verdict says something unexpected:** don't explain it away. Say you will check it, and show the
  screenshot.

## Afterwards

Showing the depth sweep update live, with a verdict that matches `--check-gates`, is what
Gate P1-4 asks for. Record the date and who watched in PRD §4.3.
