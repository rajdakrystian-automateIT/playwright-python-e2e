"""Guards for test isolation: authentication is shared, application state is not."""

import json
from pathlib import Path

import pytest
from pytest_playwright.pytest_playwright import CreateContextCallback

from data.products import BACKPACK, BIKE_LIGHT
from pages import InventoryPage

pytestmark = pytest.mark.regression


def test_shared_auth_state_contains_no_app_state(auth_storage_state: Path) -> None:
    state = json.loads(auth_storage_state.read_text())

    assert [cookie["name"] for cookie in state["cookies"]] == ["session-username"]
    assert state["origins"] == [], "localStorage (cart) must not be shared between tests"


def test_cart_from_one_context_does_not_leak_into_the_next(
    inventory_page: InventoryPage,
    new_context: CreateContextCallback,
    auth_storage_state: Path,
) -> None:
    # A "previous test" fills its cart...
    inventory_page.add_to_cart(BACKPACK, BIKE_LIGHT)
    inventory_page.expect_cart_count(2)

    # ...and the next context seeded from the same shared auth starts empty.
    next_page = new_context(storage_state=auth_storage_state).new_page()
    next_inventory = InventoryPage(next_page)
    next_inventory.open()
    next_inventory.expect_loaded()
    next_inventory.expect_cart_count(0)
