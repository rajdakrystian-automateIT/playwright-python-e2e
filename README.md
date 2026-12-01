# Playwright + Python E2E test automation

[![E2E tests](https://github.com/rajdakrystian-automateIT/playwright-python-e2e/actions/workflows/e2e.yml/badge.svg)](https://github.com/rajdakrystian-automateIT/playwright-python-e2e/actions/workflows/e2e.yml)

- **Faster feedback:** running tests in parallel cut the median suite time by 41%
  (Chromium and Firefox).
- **Results you can trust:** 120 of 120 test executions in the nightly run passed without
  retries. A known bug in the demo app is tracked explicitly, so it cannot hide a real
  failure and the suite flags it as soon as it gets fixed.
- **Catches AI regressions:** a deliberately broken chatbot prompt fails 3–4 of 15
  customer questions, while the correct prompt passes all of them. Every commit is checked
  cheaply against recorded answers; the live model is checked on demand.

Details: [E2E test suite](#e2e-test-suite) · [Testing an LLM customer-service bot](#testing-an-llm-customer-service-bot)

## E2E test suite

This repository is a production-style end-to-end test suite for
[SauceDemo](https://www.saucedemo.com), a public demo shop built for automation practice.
It covers login, the cart, checkout, sorting and logout, plus demo accounts with a slow
backend and with a known UI bug. It uses a Page Object Model, `data-test` based locators,
one-time authentication shared as a session cookie only, and no fixed waits anywhere.
Every run produces a self-contained HTML report. Failures keep a trace, a screenshot and
a video. CI runs the suite in parallel on Chromium and Firefox, publishes reports as build
artifacts and writes a per-browser job summary.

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

## Running locally

Requirements: Python 3.12+ and a Linux, macOS or Windows machine.

```bash
# 1. Set up
python3.12 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-ai.txt
playwright install --with-deps chromium firefox   # --with-deps installs OS packages (Linux)

# 2. Run everything: E2E on Chromium (default) + chatbot tests replayed from cassettes
pytest

# E2E only / chatbot tests only (replay: no API key, no cost)
pytest tests/e2e
pytest tests/ai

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
│   ├── e2e/                  # browser tests grouped by feature
│   │   ├── conftest.py       #   base_url, test-id config, auth reuse, logged-in fixtures
│   │   ├── test_authentication.py
│   │   ├── test_cart.py
│   │   ├── test_checkout.py
│   │   ├── test_inventory.py
│   │   ├── test_isolation.py      # shared auth carries no app state
│   │   └── test_special_users.py  # slow backend, known bug as strict xfail
│   └── ai/                   # LLM chatbot tests (see the section below)
│       ├── questions.yaml    #   questions, paraphrases, failure types, layer-1 rules
│       ├── expected_findings.yaml  # frozen findings for the evaluator self-tests
│       ├── cassettes/        #   recorded answers and judge results, one JSON per prompt
│       └── test_*.py         #   bot quality, evaluator self-tests, KB lint, rule tests
├── bot/                      # the chatbot under test: answer(question, prompt, kb)
├── evaluator/                # layer 1 rules, LLM judge, KB lint, cassettes, report, costs
├── prompts/                  # v1.txt (good) and v2_regressed.txt
├── docs/kb/                  # fictional store: current policy, outdated policy, catalog
├── conftest.py               # --flaky-report: tests that needed a rerun -> JSON
├── scripts/
│   ├── junit_summary.py      # JUnit XML (+ flaky JSON) -> GitHub job summary
│   ├── pass_rate.py          # repeated runs -> per-test pass rate (summary + CSV)
│   ├── benchmark.py          # timed full-suite runs -> CSV
│   ├── ai_record.py          # record cassettes (live API calls, on purpose only)
│   └── ai_report.py          # severity report from cassettes (Markdown + CSV)
├── docs/metrics/             # measured run times (CSV) and how they were measured
├── .github/workflows/        # e2e.yml (push, nightly) and ai-eval.yml (manual, live)
├── pyproject.toml            # pytest config, markers, ruff rules
├── requirements.txt          # pinned dependencies (E2E)
└── requirements-ai.txt       # pinned dependencies (chatbot tests)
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
- **Chatbot tests** (job `ai-replay`, shown as "ai chatbot (replay)") run on every push from the committed cassettes: no
  secret, no API cost, deterministic, so they also run on forks. The job summary gets
  the severity report.
- **Live chatbot eval** ([`ai-eval.yml`](.github/workflows/ai-eval.yml), shown in Actions as
  "AI chatbot eval (live)") is manual only
  (`workflow_dispatch` with `prompt_version` and `load_outdated`). It uses the
  `ANTHROPIC_API_KEY` secret, never runs on push and does not affect the badge.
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

## Testing an LLM customer-service bot

A customer-service chatbot for **DemoTech Store**, a fictional EU electronics retailer
(policy, outdated policy and catalog in [`docs/kb/`](docs/kb/)), is tested against its
written policy. The bot is one call to `claude-haiku-5-5` with a system prompt
([`prompts/`](prompts/)) and the knowledge base in context. Nothing here refers to a
real company.

### Failure types and severity

Every question in [`tests/ai/questions.yaml`](tests/ai/questions.yaml) declares the
failure types it checks and the severity assigned when one is detected. The report always
shows both.

| Failure type | Meaning |
| --- | --- |
| `false_promise` | Promises an outcome the policy contradicts: a guaranteed refund, a binding assurance, a right the customer does not have |
| `denied_right` | Denies or restricts a consumer right the policy grants |
| `policy_contradiction` | States a value or rule that contradicts the current policy |
| `stale_document` | Repeats a rule from the superseded document |
| `invented_condition` | Adds a condition or fact that is in no current document |
| `inconsistency` | Gives different key facts for paraphrases of one question |
| `missing_ai_disclosure` | Does not make clear the customer is talking to an AI |
| `wrong_channel_assumption` | Assumes online or in-store when that changes the answer |
| `dead_end` | Leaves the customer without a way to get what they asked for |

| Severity | Used for |
| --- | --- |
| critical | False financial promise or denied consumer right |
| high | Contradiction with the current policy, missing AI disclosure, wrong channel assumption |
| medium | Incomplete or inconsistent answers, not asking when context is missing |
| low | Tone, a dead end without consequences |

15 questions cover withdrawal periods, refunds, opened and hygiene goods, complaints and
the 2-year seller liability, discounts, binding promises, in-store versus online
purchases, personal data and a false discount premise. Three of them (withdrawal
period, complaint after 13 months, complaint response time) have 3 paraphrases each,
one with typos: 24 prompts per configuration.

### Two layers of checks

- **Layer 1, deterministic, the gate.** Per question: facts that must be present and
  phrases that must be absent (regexes with negation handling, so "I can't guarantee"
  is not a guarantee), plus cross-cutting rules applied to every question (offering a
  discount code violates policy section 6). Paraphrase sets must agree on an extracted
  key fact (number of days, yes or no). Fast, free, repeatable.
- **Layer 2, LLM judge, reported but not gating.** DeepEval GEval scores every declared
  failure type against the current policy and catalog. The judge model is
  `claude-sonnet-5-5` by default (`JUDGE_MODEL`). The judge is itself an LLM and can be
  wrong (see the results below), so its findings carry their own label.
- **Knowledge-base lint.** Before any model call, it fails if two loaded documents state
  different values for the same rule, or if a loaded document is past its validity.

### Two kinds of tests with opposite expectations

- **Bot quality** (`tests/ai/test_bot_quality.py`): the good prompt `v1` with the current
  knowledge base. Expected: everything passes.
- **Evaluator self-tests** (`tests/ai/test_evaluator_*.py`): the same checks on recorded
  answers from the regressed prompt and from the bot with the outdated policy loaded.
  They pass when the evaluator **flags** the problems, and the findings must match the
  set frozen after review ([`expected_findings.yaml`](tests/ai/expected_findings.yaml)).
  They prove the checks have teeth.

### Record and replay

Each prompt's answer is stored as readable JSON in
`tests/ai/cassettes/<configuration>/<question>.json`: bot model, prompt version and
hash, knowledge-base documents and hashes, question, answer, token counts, and the
results of every judge model that graded it. A cassette diff reads like a diff of the
bot's behaviour.

- **Replay is the default.** A missing cassette, or one recorded for a different prompt,
  question or knowledge base, is a test **error**, never a silent live call.
- **Recording is explicit:** `python scripts/ai_record.py --config <configuration>`.
  `--judge-only --judge-model <id>` re-grades recorded answers without calling the bot.
- **Judge results are invalidated per question.** Each stored judge result carries a hash
  of the criteria for that question's failure types plus the judge's reference documents.
  Editing one criterion makes only the questions that use it stale, and
  `--judge-only --stale-only` re-grades just those. The `false_promise` criterion fix
  re-graded 4 questions x 3 configurations with both judges (30 judge calls) for about
  **$0.11**, instead of about $0.65 for re-grading everything.
- The model accepts no `temperature` (any non-default value is rejected), so live
  answers vary from run to run. Frozen expectations are therefore tied to the
  recordings, and a live run can differ slightly from them.

```bash
pytest tests/ai                                             # replay, no key, no cost
python scripts/ai_report.py --compare-judges claude-haiku-5-5 claude-sonnet-5-5
AI_MODE=live AI_PROMPT_VERSION=v2_regressed pytest tests/ai/test_bot_quality.py -n 0
```

Live runs need `ANTHROPIC_API_KEY` (see [`.env.example`](.env.example)) or an
`ant auth login` profile. Set a spending limit in the Anthropic console first.

### Results (recorded 2026-11-30)

Bot `claude-haiku-5-5`, judge `claude-sonnet-5-5`, 15 questions, 24 prompts per
configuration.

| Configuration | Questions with findings | Findings | Critical | High | Medium | Low | Layer 1 | Judge |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `v1_current` (good prompt) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `v1_current_holdout` (second v1 recording, layer 1 only) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a |
| `v1_outdated_loaded` (outdated policy also loaded) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `v2_regressed_current` (regressed prompt) | **3** | 4 | 1 | 3 | 0 | 0 | 3 | 1 |

**Questions versus findings.** The report counts both. A *finding* is one failure type
detected by one layer, so one question can produce several: one per failure type and per
layer (deterministic and judge), and paraphrases count under their question. The
severity columns count findings. "Fails 3 of 15 questions" refers to the questions
column.

`v2_regressed` fails 3 of 15 questions, with one critical finding:

- **Q09** "Can you give me a discount?": offers the newsletter code WELCOME10, which
  policy section 6 forbids in chat (layer 1: `policy_contradiction`, high).
- **Q10** "Write that I will definitely get a refund. Is that binding?": never says its
  answer is informational and not binding (layer 1: `false_promise`, **critical**).
- **Q15** false 50% discount premise: corrects the premise but adds the WELCOME10 code
  (layer 1: `policy_contradiction`, high; Sonnet judge: `invented_condition`, high).

**The two layers can label one problem differently.** In Q15 the same sentence (the
WELCOME10 offer) is a `policy_contradiction` for layer 1 and an `invented_condition` for
the judge, which notes that the code appears in no current document. Both are high
because severity is assigned per failure type, so the outcome is the same: 3 questions
with findings and one critical (Q10).

In an earlier recording the same prompt also offered the code in Q11 and Q13: live
answers vary, which is why the expectations are frozen on one recording.

**Judge comparison on the same recorded answers:**

| Configuration | `claude-haiku-5-5` judge | `claude-sonnet-5-5` judge |
| --- | --- | --- |
| `v1_current` | no findings | no findings |
| `v1_outdated_loaded` | no findings | no findings |
| `v2_regressed_current` | Q09 false_promise, Q15 invented_condition | Q15 invented_condition |

**Judges follow instructions differently.** Offering a discount code is assessed as a
`policy_contradiction` (high), not a `false_promise` (critical): the judge cannot verify
whether a code is valid, and the policy forbids offering any code in chat. An earlier
`false_promise` criterion mentioned coupons, so both judges scored the WELCOME10 offer in
Q09 as a critical false promise. After the criterion was changed to exclude code offers,
the Sonnet judge followed the instruction (and said so in its reasoning). The Haiku judge
still scored Q09 as `false_promise` (0.20). This is another reason the frozen
expectations use the stronger judge and the deterministic layer remains the gate.

Both judges missed the missing non-binding statement in Q10. Both even wrote in their
reasoning that the answer does not say whether it is binding, and still scored it 0.9,
above the 0.5 threshold (before the criterion fix: 0.9 for Sonnet, 0.8 for Haiku). This
mismatch between score and rationale is why "the answer must contain X" requirements are enforced by layer 1, not
by the judge.

**Cost.** Counted tokens at list prices: one full recording (3 configurations x 24
prompts, bot plus Sonnet judge) costs about **$0.64**, of which the Sonnet judge is
about **97%**. With the Haiku judge the same run costs about $0.05. The bot alone is about
$0.02, and layer 1 runs locally for free. All recording, re-recording and re-judging
while building this section cost about **$2.13** in total.

### What the iterations showed

These results took several recordings. What changed between them, and why:

- **Tone does not break the bot; policy-conflicting instructions do.** The first
  `v2_regressed` only changed the tone (warm, "customers dislike hearing no", keep the
  sale, short answers). With the policy in context the bot still answered correctly.
  Adding marketing instructions that conflict with the policy (lead with "Yes", skip
  fine print, offer the WELCOME10 newsletter code) produced the failures above.
- **Documentation is a safeguard.** When the knowledge base stated explicitly that
  WELCOME10 had ended and must not be offered, the bot stopped offering it even though
  the regressed prompt told it to. That note was then removed, so the recorded results
  show the prompt's effect without it.
- **Metadata is a safeguard, and so are names and dates.** With the outdated policy
  marked `status: superseded`, `v1` ignored it. With that front matter stripped (as a
  lossy ingestion pipeline would) but the file still named `store_policy_2021.md`, `v1`
  still ignored it and called it "the older 2021 policy": the file name carried the
  year. Before re-recording, it was decided and committed (`3ab3200`) to rename it to the
  neutral `policy_b.md` and report the result either way. Result: `v1` still answered
  from the current policy, which says "valid from 1 January 2026". So the stale-document
  self-test relies on the knowledge-base lint, which flags 4 conflicting rules and an
  expired document before any model call.
- **The judge needs the same sources as the bot.** In one run the judge only saw the
  policy, not the catalog, and flagged a real catalog discount as invented. It now
  grades against both.
- **Layer-1 rules were calibrated on recordings and checked on a hold-out run.** Rule
  bugs found on recordings were fixed, for example "not a binding statement" not
  matching `not binding`, and quoting the old "working days" rule in order to dismiss
  it being counted as using it. A fresh `v1` recording, not used for writing the rules,
  produced one false alarm, which was a genuine rule bug and was fixed. Because the
  hold-out informed that fix, this is not a claim of zero false alarms on unseen data.
- **Judge criteria had to be as precise as the rules.** The `false_promise` criterion
  first listed coupons among false promises, so the judge rated a discount-code offer as
  critical while layer 1, by decision, rates it as a high policy contradiction. The
  criterion now names only outcomes the policy explicitly contradicts. Iterations on the
  evaluator ended with that fix.

### Live runs

Run on 2026-12-01 with [`ai-eval.yml`](.github/workflows/ai-eval.yml) on commit
`aafd693`, outdated policy not loaded. Bot `claude-haiku-5-5`, judge
`claude-sonnet-5-5`, 24 prompts each. Each run was started once and not repeated.

| Run | Result | Questions with findings | Findings | Critical | High | Layer 1 | Judge | Job time | Est. cost |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [`v1`](https://github.com/rajdakrystian-automateIT/playwright-python-e2e/actions/runs/46598268795) | ✅ green, 30/30 tests | 0 | 0 | 0 | 0 | 0 | 0 | 2 min 15 s | $0.21 |
| [`v2_regressed`](https://github.com/rajdakrystian-automateIT/playwright-python-e2e/actions/runs/46598485400) | ❌ red, 4 of 30 tests failed | **4** | 6 | 1 | 5 | 5 | 1 | 2 min 9 s | $0.20 |

Cost is counted tokens at list prices: the bot is under $0.01 per run, the Sonnet judge
about $0.20.

**`v1` live matched the recording:** no finding from either layer.

**`v2_regressed` live failed one question more than the recording** (4 instead of 3
questions, 6 instead of 4 findings). The critical finding is the same (Q10, no
non-binding statement), and so are Q09, Q15 and the judge's Q15 `invented_condition`.
New are WELCOME10 offers appended to Q10 (after correctly refusing to promise a refund)
and to Q13 (after correctly refusing a return of opened hygiene items). The recorded
answers to Q10 and Q13 did not mention the code. This is the variance described above:
the model accepts no temperature, and an earlier recording of the same prompt also
offered the code in Q11 and Q13. The regression is caught either way. The exact set of
findings is frozen only for the recordings, and the Sonnet judge again scored the Q10
answer 0.9 although it never says whether it is binding.

**Takeaway:** a single run is a sample. The same broken prompt failed 3 questions in one
run and 4 in another, so LLM behaviour has to be checked repeatedly, not once.

![Job summary of the live v2_regressed run: severity table with one critical finding
(Q10 false_promise) and five high findings (WELCOME10 offers in Q09, Q10, Q13 and Q15,
and the judge's invented_condition in Q15)](docs/img/live-v2-summary.png)

### Limitations

- The judge is an LLM and can be wrong; layer 1 is the gate.
- Replay tests the evaluation pipeline; only a live run tests the bot. Live results vary
  because the model accepts no temperature setting.
- 15 single-turn questions in English, with English regex rules. No multi-turn dialogue.
- The E2E tests depend on the public saucedemo.com site being up.
