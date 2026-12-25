# Live dashboard

QUAN-33 to QUAN-37, QUAN-55, QUAN-56 · PRD §6.6, §7 FR-15 to FR-18, §8 NFR-07 and NFR-08

The Streamlit app shows results as they are saved, and says whether they add up to a quantum
advantage. All of it is in `app/main.py`.

## Starting it

```bash
OMP_NUM_THREADS=1 python -m streamlit run app/main.py
```

`OMP_NUM_THREADS=1` matters: without it the noisy simulator starts too many threads and can run
much more slowly. For the presentation itself, see [demo-script.md](demo-script.md).

## What is on the page

| Part | What it does |
|---|---|
| **Quantum Advantage Verdict** | One of `not enough data yet`, `no advantage found`, `accuracy edge found`, `speed edge found` |
| **Recent saved results** | The 10 newest files in `results/`. A dash means the field doesn't apply, such as depth for a classical method |
| **Start benchmark** | Runs the method picked in the sidebar, or all five, once |
| **Live Depth Sweep** | Runs the four classical methods, then QAOA at each depth, adding points to the chart as they finish |

Only case14 is offered, because the charts need the exact optimum.

## How it stays current

The verdict and the recent results are Streamlit fragments with `run_every="1s"`. Each second
they re-read `results/`, so a new file shows up within NFR-07's 2 seconds, whether the app or a
separate terminal wrote it. This is polling: there is no file watcher. A file that is still being
written can't be parsed yet, so it is skipped until the next second.

The two charts are different. They show only the run started from that button, not files from
elsewhere.

## The verdict

The panel calls `baselines.benchmark.verdict()`, the same function `--check-gates` uses, and only
displays the answer. The rules are in [gate-checking.md](gate-checking.md). The dashboard must
never work out its own version.

Every click saves results with **one** seed. The verdict ignores any configuration with fewer than
5, so a few clicks can't change it. To give it something to judge, run many seeds from the CLI:

```bash
python scripts/run_experiment.py --all --depths 1-6 --seeds 0-4 --budget 2000
```

## The depth sweep

- **Sweep depths** picks the range, from 1 to 6.
- **Include noisy QAOA** adds a second line, and is much slower. See [noise-model.md](noise-model.md).
- **Warm-start** begins each depth from the previous depth's angles instead of random ones. The
  range has to start at 1, otherwise the button is disabled.
- Dashed lines are the classical methods, run once with the same seed and budget. They have no
  depth, so they are flat.
- The gap axis is a symlog scale, so small and very large gaps both fit. Equal distances on it
  are not equal differences.

A sweep is one seed, so its line jumps around. It shows the method working, not evidence.

## Tests

[`tests/test_app.py`](../tests/test_app.py) runs the page with Streamlit's test tool and a stand-in
solver: the dash for missing values, depths up to 6, the warm-start chain, and the blocked button.
