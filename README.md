# Playwright + Python E2E test automation

[![E2E tests](https://github.com/rajdakrystian-automateIT/playwright-python-e2e/actions/workflows/e2e.yml/badge.svg)](https://github.com/rajdakrystian-automateIT/playwright-python-e2e/actions/workflows/e2e.yml)

This repository is a production-style end-to-end test suite for
[SauceDemo](https://www.saucedemo.com), a public demo shop built for automation practice.
It covers login, the cart, checkout, sorting and logout with a Page Object Model,
`data-test` based locators, one-time authentication reused through Playwright storage
state, and no fixed waits anywhere. Every run produces a self-contained HTML report.
Failures keep a trace, a screenshot and a video. CI runs the suite on Chromium and
Firefox, publishes reports as build artifacts and writes a per-browser job summary.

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
```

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
│       └── test_inventory.py
├── scripts/junit_summary.py  # JUnit XML -> GitHub job summary table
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

**Authentication reuse via `storage_state`.** A session-scoped fixture logs in through
the UI **once per browser** and saves cookies and localStorage to a file. Every test that
needs a logged-in user gets a **new** browser context seeded from that file. This keeps
the speed of a single login and the isolation of a fresh context: cart contents from one
test never leak into another. The login flow itself is still covered by its own tests.

**No fixed waits.** There is no `time.sleep`, `wait_for_timeout` or hard-coded delay. The
suite relies on Playwright's auto-waiting for actions and on `expect(...)` assertions,
which retry until the condition holds or time out. When a getter must read a list, it
first waits for a state that proves the UI has settled. For example, sorting waits for
the active sort label to change before it reads prices.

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
- A **job summary** table shows passed / failed / skipped counts and the duration per
  browser, and lists any failing tests.
- Out of courtesy to a shared public demo site, the suite runs serially. Superseded runs
  on the same branch are cancelled. There is no load or stress testing.

## Roadmap

- **Week 2: speed and stability.** Flakiness handling (detection, quarantine and
  controlled retries, not blanket reruns), parallel execution with `pytest-xdist`, and
  measured execution time before and after parallelisation, reported from real CI runs.
- **Week 3: testing an LLM chatbot.** A separate, manually triggered workflow that checks
  an LLM-based support chatbot against a written policy for a fictional store. It will
  cover answer correctness, policy adherence and regression across prompt or model
  changes.
