# Execution-time metrics

All figures in this folder come from runs actually executed for this repository. Raw
per-run data is in the CSV files; nothing is extrapolated.

## Method

- Tool: [`scripts/benchmark.py`](../../scripts/benchmark.py).
- One **run** = one complete `pytest` process for one browser, timed with
  `time.perf_counter()` from process start to exit. It includes interpreter start-up,
  browser launch, the one-time login and report generation: the time a developer
  actually waits.
- **5 sequential runs per browser**, Chromium first, then Firefox. No other test
  workload ran at the same time (a desktop browser was open).
- Same command for every run except the option under test (for example `-n auto`).
- The target is the public demo site, so network latency is part of every figure.
  Treat differences of a few hundred milliseconds as noise.

## Machine (local runs)

| | |
| --- | --- |
| CPU | AMD Ryzen 3 5300U, 4 cores / 8 threads |
| RAM | 6 GB (about 1 GB free during measurement) |
| OS | Ubuntu 26.04.1 LTS, Linux 7.0.0-44 |
| Python | 3.14.4 (CI uses 3.12) |
| Playwright | 1.65.2; Chromium 159.0.8154.6, Firefox 159.0 |

## Files

| File | What | Date |
| --- | --- | --- |
| `baseline.csv` | Week 1 suite, serial (no xdist), 9 tests per browser | 2026-11-30 |
| `serial.csv` | Week 2 suite, serial (`-n 0`), 13 tests per browser | 2026-11-30 |
| `parallel.csv` | Week 2 suite, parallel (`-n 2`), 13 tests per browser | 2026-11-30 |

`baseline.csv` measured a smaller suite and is kept for history only. Compare
`serial.csv` with `parallel.csv`: same suite, same machine, same session.

## Results: serial vs parallel

| Browser | Serial median (min-max) | Parallel `-n 2` median (min-max) | Change |
| --- | ---: | ---: | ---: |
| Chromium | 26.55 s (26.14-27.90) | 15.71 s (14.76-20.13) | −41% |
| Firefox | 37.59 s (35.08-38.55) | 22.27 s (21.12-23.36) | −41% |

All 20 runs: 13 tests each, 0 failures (the one strict `xfail` counts as expected).

Why `-n 2` and not `-n auto`: each worker starts its own browser. With `-n auto`
(8 workers) the 6 GB machine ran out of memory and systemd-oomd killed the session,
so `-n auto` has no local figure. CI runners use `-n auto`.

Reproduce:

```bash
python scripts/benchmark.py --label serial --out docs/metrics/serial.csv -- -n 0
python scripts/benchmark.py --label parallel-n2 --out docs/metrics/parallel.csv -- -n 2
```

