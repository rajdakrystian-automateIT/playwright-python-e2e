"""Shared fixtures.

Authentication is performed through the UI once per browser per worker; only the
resulting session cookie is reused by tests that need a logged-in user. Application
state (the cart lives in localStorage) is deliberately NOT carried over, and every test
gets a fresh browser context, so tests share no state and can run in any order.
"""

import json
import os
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Playwright
from pytest_playwright.pytest_playwright import CreateContextCallback

from data.users import STANDARD_USER
from pages import InventoryPage, LoginPage

DEFAULT_BASE_URL = "https://www.saucedemo.com"
TEST_ID_ATTRIBUTE = "data-test"


@pytest.fixture(scope="session")
def base_url() -> str:
    """Target environment; override with the BASE_URL environment variable."""
    return os.environ.get("BASE_URL", DEFAULT_BASE_URL).rstrip("/")


@pytest.fixture(scope="session", autouse=True)
def _configure_test_id_attribute(playwright: Playwright) -> None:
    """Make ``get_by_test_id()`` target the app's ``data-test`` attribute."""
    playwright.selectors.set_test_id_attribute(TEST_ID_ATTRIBUTE)


@pytest.fixture(scope="session")
def auth_storage_state(
    browser: Browser,
    browser_context_args: dict,
    tmp_path_factory: pytest.TempPathFactory,
) -> Path:
    """Log in once per browser and persist ONLY the authentication.

    ``context.storage_state()`` captures cookies *and* localStorage. The app keeps the
    cart in localStorage, so reusing the full state would let cart contents leak into
    every test seeded from it. We keep the cookies (the session) and drop all origins.

    Note: the demo app's session cookie expires 10 minutes after login, far longer than
    this suite runs. A much larger suite would need to refresh it.
    """
    state_file = tmp_path_factory.mktemp("auth") / f"{browser.browser_type.name}.json"
    context = browser.new_context(**browser_context_args)
    try:
        page = context.new_page()
        login_page = LoginPage(page)
        login_page.open()
        login_page.login(STANDARD_USER)
        InventoryPage(page).expect_loaded()
        state = context.storage_state()
    finally:
        context.close()
    auth_only = {"cookies": state["cookies"], "origins": []}
    state_file.write_text(json.dumps(auth_only))
    return state_file


@pytest.fixture
def logged_in_page(new_context: CreateContextCallback, auth_storage_state: Path) -> Page:
    """A fresh page in a new context that is already authenticated as standard_user.

    Built on pytest-playwright's ``new_context`` so tracing, video and screenshots on
    failure work exactly as for the built-in ``page`` fixture.
    """
    context = new_context(storage_state=auth_storage_state)
    return context.new_page()


@pytest.fixture
def inventory_page(logged_in_page: Page) -> InventoryPage:
    """Logged-in user on the product list: the starting point of most scenarios."""
    inventory = InventoryPage(logged_in_page)
    inventory.open()
    inventory.expect_loaded()
    return inventory
