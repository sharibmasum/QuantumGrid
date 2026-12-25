# Tech Summit demo script

QUAN-49 · PRD §5.5, §6.6, Gate P1-4 · Dashboard reference: [dashboard.md](dashboard.md)

About 6 minutes. **The message: we built a fair test of whether a quantum algorithm beats classical
ones at splitting a power grid. So far we can't show that it does, and we can tell you exactly what is
still in the way.**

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

It should end with `Verdict (case14): no advantage found`. If it says anything else, stop and find
out why before presenting.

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
| 0:00 | Show the verdict panel | "Power grids sometimes have to be split into two balanced halves. Quantum computers are often said to be good at this kind of problem. We tested that. This panel is the answer our code computes from the data: *no advantage found*." |
| 1:00 | Click **Start benchmark** | "Five methods, one grid with 14 connection points, and the same scoring for all of them. Four are ordinary algorithms. The fifth, QAOA, is the quantum one, on a simulated quantum computer." |
| 2:00 | Scroll through the five zone maps | "The colours are the two halves. The gap is how far each answer is from the perfect one, which we can work out exactly at this size." |
| 2:45 | Click **Start depth sweep (1–6)** | "Research suggests QAOA gets better as the circuit gets deeper, from about four layers. Watch the black line. The dashed lines are the ordinary methods." |
| 4:00 | Point at the finished chart | "This is one run, so the line jumps around. That is why we don't judge from one run. Behind the verdict are 20 runs of every setting." |
| 5:00 | Back to the verdict panel | "Over those 20 runs, QAOA's best setting was about 9% from perfect. Random guessing, with the same number of tries, was about 8%." |
| 5:30 | Close | "We can't claim a quantum advantage, and we'd rather show you that than a lucky run. The test also showed us that our quantum circuit isn't tuned well yet. Fixing that is next." |

With the settings above, on one laptop that was also busy with other work, the benchmark took 3 seconds
and the depth sweep 30. Time both on your machine when you rehearse, and adjust the times above.

One live run can go either way. If QAOA beats a dashed line, say: "It won this round. One round isn't
evidence, and the verdict didn't move, because it needs at least five."

## The numbers you can say

Each is a mean from PRD §4.3, on a simulator without noise.

| Say | Exact | Run |
|---|---|---|
| "QAOA was about 9% from perfect" | 9.2% | case14, p=2, random start, budget 2,000, 20 seeds |
| "Random guessing was about 8%" | 8.3% | case14, budget 2,000, 20 seeds |
| "On a grid twice the size, the best ordinary method's cost was less than half of QAOA's" | 30.98 against 72.16 | case30, spectral against QAOA p=2, budget 2,000, 20 seeds |

## Questions you will get

**So does quantum win?**
We can't show that it does. On both grids, QAOA had no reliable advantage over ordinary methods. Our
literature review also found no proven practical advantage for this kind of problem at sizes anyone can
run today (PRD §5.5). But our own QAOA isn't tuned well yet, so this isn't the last word on it.

**What do you mean, not tuned well?**
The circuit has dials, called angles, that a computer adjusts. Ours start far from any useful setting,
and the search rarely finds its way back, so the circuit does little better than guessing. In a first
check on the small grid, better angles brought the gap down to 4.5%, against 8.4% for random guessing.
That is a lead, not a result: finding those angles took extra work we haven't counted (PRD §4.3).

**Didn't a paper show QAOA beating classical algorithms?**
Yes, on average over many random graphs, on a simpler problem, with four or more layers
([source](https://quantum-journal.org/papers/q-2025-10-22-1892/)). We tested up to six layers on two
standard test grids and didn't see it. But our angles weren't well tuned, so this doesn't disprove it.

**Is random guessing really that good?**
On this small grid, yes. There are 8,192 possible splits and we allow 2,000 tries. On the larger grid
random guessing is poor, and ordinary algorithms built for the job win clearly.

**Did QAOA beat random guessing on the larger grid?**
Yes, but not because of the quantum part. There we solve the grid in pieces. When we replaced the
quantum circuit with coin flips and kept the pieces, the result was just as good. That may change once
the circuit is tuned
([scaling-case30.md](scaling-case30.md)).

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
