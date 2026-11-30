import pytest

from data.products import BACKPACK, BIKE_LIGHT
from pages import CartPage, InventoryPage

pytestmark = pytest.mark.regression


@pytest.mark.smoke
def test_adding_two_items_updates_badge_and_cart(inventory_page: InventoryPage) -> None:
    inventory_page.expect_cart_count(0)

    inventory_page.add_to_cart(BACKPACK, BIKE_LIGHT)

    inventory_page.expect_cart_count(2)
    inventory_page.open_cart()
    cart = CartPage(inventory_page.page)
    cart.expect_loaded()
    cart.expect_items(BACKPACK, BIKE_LIGHT)


def test_removing_an_item_updates_badge_and_cart(inventory_page: InventoryPage) -> None:
    inventory_page.add_to_cart(BACKPACK, BIKE_LIGHT)
    inventory_page.open_cart()
    cart = CartPage(inventory_page.page)
    cart.expect_items(BACKPACK, BIKE_LIGHT)

    cart.remove(BACKPACK)

    cart.expect_cart_count(1)
    cart.expect_items(BIKE_LIGHT)
