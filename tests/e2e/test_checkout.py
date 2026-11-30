import pytest

from data import messages
from data.checkout import CUSTOMER_WITHOUT_POSTAL_CODE, VALID_CUSTOMER
from data.products import BACKPACK, BIKE_LIGHT
from pages import (
    CartPage,
    CheckoutCompletePage,
    CheckoutInformationPage,
    CheckoutOverviewPage,
    InventoryPage,
)

pytestmark = pytest.mark.regression


def _start_checkout(inventory_page: InventoryPage) -> CheckoutInformationPage:
    inventory_page.add_to_cart(BACKPACK, BIKE_LIGHT)
    inventory_page.open_cart()
    CartPage(inventory_page.page).checkout()
    information = CheckoutInformationPage(inventory_page.page)
    information.expect_loaded()
    return information


@pytest.mark.smoke
def test_checkout_happy_path_totals_match(inventory_page: InventoryPage) -> None:
    information = _start_checkout(inventory_page)

    information.submit(VALID_CUSTOMER)

    overview = CheckoutOverviewPage(inventory_page.page)
    overview.expect_loaded()
    expected_prices = [BACKPACK.price, BIKE_LIGHT.price]
    assert overview.item_prices() == expected_prices
    assert overview.subtotal() == sum(expected_prices)
    assert overview.tax() > 0
    assert overview.total() == overview.subtotal() + overview.tax()

    overview.finish()

    complete = CheckoutCompletePage(inventory_page.page)
    complete.expect_loaded()
    complete.expect_order_confirmed(messages.ORDER_COMPLETE_HEADER)
    complete.expect_cart_count(0)


def test_checkout_requires_postal_code(inventory_page: InventoryPage) -> None:
    information = _start_checkout(inventory_page)

    information.submit(CUSTOMER_WITHOUT_POSTAL_CODE)

    information.expect_error(messages.POSTAL_CODE_REQUIRED_ERROR)
    information.expect_loaded()
