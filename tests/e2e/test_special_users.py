"""Demo accounts with built-in misbehaviour: a slow backend and a known UI bug."""

import pytest
from playwright.sync_api import Page

from data.users import PERFORMANCE_GLITCH_USER, PROBLEM_USER, User
from pages import InventoryPage, LoginPage, SortOption

pytestmark = pytest.mark.regression

# performance_glitch_user logs in in about 5 s (measured), right at the default 5 s
# expect timeout. The wait gets an explicit, generous upper bound instead of a sleep:
# the test continues the moment the page is ready and fails only if it never is.
SLOW_LOGIN_TIMEOUT_MS = 15_000


def _log_in(page: Page, user: User) -> InventoryPage:
    login = LoginPage(page)
    login.open()
    login.login(user)
    return InventoryPage(page)


def test_performance_glitch_user_logs_in_despite_slow_response(page: Page) -> None:
    inventory = _log_in(page, PERFORMANCE_GLITCH_USER)

    inventory.expect_loaded(timeout=SLOW_LOGIN_TIMEOUT_MS)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Known bug: for problem_user the sort dropdown does not change the order",
)
def test_problem_user_can_sort_by_price(page: Page) -> None:
    inventory = _log_in(page, PROBLEM_USER)
    inventory.expect_loaded()

    # Same check that passes for standard_user in test_inventory.py. strict=True turns an
    # unexpected pass into a failure, so a fix is noticed and this marker gets removed.
    inventory.sort_by(SortOption.PRICE_LOW_TO_HIGH)

    prices = inventory.item_prices()
    assert prices == sorted(prices)
