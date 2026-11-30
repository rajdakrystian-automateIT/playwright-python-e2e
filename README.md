# Playwright + Python E2E test automation

[![E2E tests](https://github.com/rajdakrystian-automateIT/playwright-python-e2e/actions/workflows/e2e.yml/badge.svg)](https://github.com/rajdakrystian-automateIT/playwright-python-e2e/actions/workflows/e2e.yml)

**Parallel execution cut suite time by 41% on both browsers**, measured over 20 local runs
with 0 failures:

| Browser (13 tests) | Serial, median of 5 | Parallel `-n 2`, median of 5 | Change |
| --- | ---: | ---: | ---: |
| Chromium | 26.6 s | 15.7 s | **−41%** |
| Firefox | 37.6 s | 22.3 s | **−41%** |

Raw per-run data and method: [`docs/metrics/`](docs/metrics/). Measured on a 4-core,
6 GB laptop against the live public site, so network latency is included.

- **Flaky tests are visible, not hidden.** CI retries a failed test twice, and every test
  that passed only on a retry is listed as **FLAKY** in the job summary with its browser.
- **Nightly stability run.** The whole suite runs 5 times per browser without retries.
  A per-test pass rate goes to the job summary and to a CSV artifact.
- **Known bugs are pinned, not skipped.** A real bug in the demo app is a strict `xfail`,
  so the build turns red the day it is fixed and the marker has to be removed.

This repository is a production-style end-to-end test suite for
[SauceDemo](https://www.saucedemo.com), a public demo shop built for automation practice.
It covers login, the cart, checkout, sorting and logout, plus demo accounts with a slow
backend and with a known UI bug. It uses a Page Object Model, `data-test` based locators,
one-time authentication shared as a session cookie only, and no fixed waits anywhere.
Every run produces a self-contained HTML report. Failures keep a trace, a screenshot and
a video. CI runs the suite in parallel on Chromium and Firefox, publishes reports as build
artifacts and writes a per-browser job summary.

## Running locally

Requirements: Python 3.12+ and a Linux, macOS or Windows machine.

```bash
# 1. Set up
python3.12 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install --with-deps chromium firefox   # --with-deps installs OS packages (Linux)

# 2. Run everything (Chromium by default)
pytest

# Smoke tests only
pytest -m smoke

# One specific browser / both browsers
pytest --browser firefox
pytest --browser chromium --browser firefox

# Watch it run
pytest --headed --slowmo 300 -m smoke

# Another environment (defaults to https://www.saucedemo.com)
BASE_URL=https://staging.example.test pytest

# Parallelism: 2 workers by default (see pyproject.toml); -n 0 runs serially for debugging
pytest -n 0

# Retry failures and record which tests needed it; repeat the suite to measure stability
pytest --reruns 2 --flaky-report reports/flaky.json
pytest --count 5
```

Locally the default is 2 workers, not `-n auto`. Every worker runs its own browser, and
8 workers on a 6 GB machine ran out of memory. CI runners have more RAM and use `-n auto`.

### Reports and traces

- **HTML report:** `reports/report.html` is self-contained, so open it in any browser.
  Failed tests have their screenshot, video and a link to the trace embedded.
- **JUnit XML:** `reports/junit.xml` is for CI systems.
- **Traces:** kept only for failed tests, under `test-results/<test-name>/trace.zip`.
  Open one with:

  ```bash
  playwright show-trace test-results/<test-name>/trace.zip
  ```

  You can also drag the zip onto <https://trace.playwright.dev>. A trace is a
  step-by-step recording with DOM snapshots, network and console logs.

### Lint and format

```bash
ruff check .
ruff format .
```

## Project structure

```
.
├── pages/                    # Page Object Model
│   ├── base_page.py          #   navigation, URL checks, header (cart badge, menu, logout)
│   ├── login_page.py
│   ├── inventory_page.py     #   product list, add to cart, sorting
│   ├── cart_page.py
│   └── checkout_page.py      #   information, overview, complete
├── data/                     # demo users, products, customer details, expected messages
├── tests/
│   ├── conftest.py           # base_url, test-id config, auth reuse, logged-in fixtures
│   └── e2e/                  # tests grouped by feature
│       ├── test_authentication.py
│       ├── test_cart.py
│       ├── test_checkout.py
│       ├── test_inventory.py
│       ├── test_isolation.py      # shared auth carries no app state
│       └── test_special_users.py  # slow backend, known bug as strict xfail
├── conftest.py               # --flaky-report: tests that needed a rerun -> JSON
├── scripts/
│   ├── junit_summary.py      # JUnit XML (+ flaky JSON) -> GitHub job summary
│   ├── pass_rate.py          # repeated runs -> per-test pass rate (summary + CSV)
│   └── benchmark.py          # timed full-suite runs -> CSV
├── docs/metrics/             # measured run times (CSV) and how they were measured
├── .github/workflows/e2e.yml
├── pyproject.toml            # pytest config, markers, ruff rules
└── requirements.txt          # pinned dependencies
```

### Scenarios

| # | Scenario | Module | Markers |
|---|---|---|---|
| 1 | Login succeeds for `standard_user` | `test_authentication.py` | smoke, regression |
| 2 | Locked-out user sees the correct error | `test_authentication.py` | regression |
| 3 | Wrong password shows the correct error | `test_authentication.py` | regression |
| 4 | Adding two items updates the badge and cart contents | `test_cart.py` | smoke, regression |
| 5 | Removing an item updates the badge and cart | `test_cart.py` | regression |
| 6 | Full checkout: item prices, subtotal, tax and total are consistent | `test_checkout.py` | smoke, regression |
| 7 | Checkout without a postal code shows the correct error | `test_checkout.py` | regression |
| 8 | Sorting by price (low to high) orders the inventory | `test_inventory.py` | regression |
| 9 | Logout returns to login and blocks direct access to the inventory | `test_authentication.py` | regression |
| 10 | Shared auth state holds only the session cookie, no localStorage | `test_isolation.py` | regression |
| 11 | A cart filled in one context is empty in the next one | `test_isolation.py` | regression |
| 12 | `performance_glitch_user` logs in despite a ~5 s response, with no sleep | `test_special_users.py` | regression |
| 13 | `problem_user` sorting is broken: known bug, strict `xfail` | `test_special_users.py` | regression |

Each test runs in its own fresh browser context and depends on no other test, so tests can
run in any order.

## Design decisions

**Page Object Model.** Tests read as user intent (`inventory_page.add_to_cart(BACKPACK)`,
`cart.expect_items(BIKE_LIGHT)`). Page objects expose actions, `expect_*` methods built on
Playwright's web-first assertions, and typed getters (`overview.total() -> Decimal`) for
checks that need arithmetic. Locators stay private, so a markup change is fixed in one
place.

**Test-id locators.** The app marks its elements with `data-test`. The suite registers
that attribute with `selectors.set_test_id_attribute("data-test")`, so `get_by_test_id()`
is the default strategy. Where the app has no test id (the burger menu button), the suite
uses role-based locators (`get_by_role("button", name="Open Menu")`). There is no XPath
and no CSS tied to layout.

**Authentication reuse, without sharing app state.** A session-scoped fixture logs in
through the UI **once per browser and worker** and saves the result as Playwright storage
state. The app keeps the cart in localStorage, so a full `storage_state()` would carry one
test's cart into every other test. The fixture keeps **only the session cookie** and drops
localStorage. Every test then gets a **new** browser context seeded from that file.
`test_isolation.py` proves it: the saved state contains no localStorage, and a cart filled
in one context is empty in the next one. The login flow itself has its own tests.

**No fixed waits.** There is no `time.sleep`, `wait_for_timeout` or hard-coded delay. The
suite relies on Playwright's auto-waiting for actions and on `expect(...)` assertions,
which retry until the condition holds or time out. When a getter must read a list, it
first waits for a state that proves the UI has settled. For example, sorting waits for
the active sort label to change before it reads prices.

**Slow is not a reason to sleep.** `performance_glitch_user` takes about 5 s to log in,
which is exactly the default `expect` timeout, so a plain assertion would pass or fail by
luck. The test gives that one wait an explicit, named upper bound
(`SLOW_LOGIN_TIMEOUT_MS = 15_000`). It continues the moment the page is ready and fails
only if it never is. The suite-wide timeout stays unchanged.

**Known bugs as strict `xfail`.** For `problem_user`, sorting does nothing. The test runs
the same check that passes for `standard_user` and is marked
`xfail(strict=True, raises=AssertionError)`. It documents the bug, keeps the build green,
and turns red on an unexpected pass, so a fix is noticed and the marker is removed. Known
bugs are listed separately in the job summary.

**Exact money arithmetic.** Prices are parsed into `Decimal`, not `float`. The checkout
test asserts `subtotal == sum(item prices)` and `total == subtotal + tax`, so rounding
cannot cause false failures.

**Failure artifacts, success stays clean.** Defaults in `pyproject.toml`:
`--tracing=retain-on-failure --video=retain-on-failure --screenshot=only-on-failure`.
Passing tests leave nothing behind. Failing tests keep the full evidence, which is
attached to the HTML report and uploaded by CI.

**Test data in one place.** Users, products, customer details and expected UI messages
live in `data/`. Tests contain no scattered string literals. The only credentials are
the public demo accounts shown on the app's login page.

**Configurable target.** `BASE_URL` points the suite at another deployment of the same
app without code changes.

## Continuous integration

[`.github/workflows/e2e.yml`](.github/workflows/e2e.yml) runs on push, on pull requests,
nightly at 03:17 UTC, and on manual dispatch.

- Matrix: **chromium** and **firefox** (`fail-fast: false`, so both always report).
- Python 3.12 with a pip cache keyed on `requirements.txt`. Playwright browsers are
  installed with their system dependencies.
- `ruff check` and `ruff format --check` run before the tests.
- Tests produce JUnit XML and a self-contained HTML report per browser.
- Artifacts: the **HTML and JUnit reports are always uploaded**. **Traces, screenshots and
  videos** are uploaded only when a job fails.
- Tests run in parallel with `pytest-xdist` (`-n auto`).
- **Retries are visible.** A failed test is retried up to twice (`pytest-rerunfailures`),
  so one network blip on the public site does not fail the build. A root `conftest.py`
  hook records every rerun, and the summary lists tests that passed only on a retry as
  **FLAKY**, with browser and retry count. A retry is a signal to investigate, not a fix.
- A **job summary** shows passed / failed / skipped-or-xfail counts and the duration per
  browser. It also lists failing tests, known bugs (strict xfail) and flaky tests.
- **Stability job** (nightly and on manual dispatch only): the suite runs **5 times per
  browser** (`pytest-repeat`, `--count 5`) with **no retries**, so every failure counts.
  `scripts/pass_rate.py` writes a per-test pass rate to the summary and to
  `pass-rate-<browser>.csv`. The plan was 10 repetitions. 5 is enough to show a test that
  fails intermittently, and it halves the load on a shared public demo site
  (130 instead of 260 test executions per night).
- Superseded runs on the same branch are cancelled. There is no load or stress testing.

## Keeping E2E tests maintainable

Rules this suite follows, and why:

- **One place per change.** Locators live only in page objects, and texts, users and
  products live only in `data/`. A markup or copy change is a one-line fix.
- **Locators from the app's contract.** `data-test` ids first, then roles and accessible
  names. No XPath and no layout-dependent CSS, because those break on cosmetic changes.
- **Tests state intent, page objects state mechanics.** A test reads as user steps and
  expectations, with no selectors and no waits inline.
- **Wait for state, never for time.** Web-first assertions retry until the UI is in the
  expected state. A legitimately slow path gets an explicit, named timeout on that one
  wait, never a `sleep` and never a raised global timeout.
- **Independent tests.** Each test has a fresh context and no shared app state, and
  `pytest-randomly` shuffles the order on every run, so hidden dependencies show up early.
  Isolation itself is covered by a test.
- **A red build has one meaning.** Known bugs are strict `xfail` with a reason, not
  `skip`. Retries are reported as FLAKY, not swallowed. Lint and format run before tests.
- **Evidence only on failure.** A trace, video and screenshot are kept for failing tests
  only, so artifacts stay small and every saved file is worth opening.
- **Measure before optimising.** Run time is measured with a script and stored as CSV
  ([`docs/metrics/`](docs/metrics/)) before and after a change. A speed-up claim without
  data does not go in this README.

## Roadmap

- **Week 3: testing an LLM chatbot.** A separate, manually triggered workflow that checks
  an LLM-based support chatbot against a written policy for a fictional store. It will
  cover answer correctness, policy adherence and regression across prompt or model
  changes.
