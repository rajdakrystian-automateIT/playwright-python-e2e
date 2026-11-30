# Execution-time metrics

All figures in this folder come from runs actually executed for this repository. Raw
per-run data is in the CSV files; nothing is extrapolated.

## Method

- Tool: [`scripts/benchmark.py`](../../scripts/benchmark.py).
- One **run** = one complete `pytest` process for one browser, timed with
  `time.perf_counter()` from process start to exit. It includes interpreter start-up,
  browser launch, the one-time login and report generation: the time a developer
  actually waits.
- **5 sequential runs per browser**, Chromium first, then Firefox. No other test or
  browser workload ran on the machine at the same time.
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
