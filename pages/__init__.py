"""Page Object Model for the demo shop.

Page objects expose user-level actions (``login``, ``add_to_cart``) plus two kinds of
read access:

* ``expect_*`` methods, which wrap Playwright web-first assertions and retry until the
  UI reaches the expected state;
* typed getters (``item_prices``, ``total``) that return plain values once the page is
  in a stable state, for checks that need computation in the test.

Raw locators stay private to the page objects.
"""

from pages.cart_page import CartPage
from pages.checkout_page import (
    CheckoutCompletePage,
    CheckoutInformationPage,
    CheckoutOverviewPage,
)
from pages.inventory_page import InventoryPage, SortOption
from pages.login_page import LoginPage

__all__ = [
    "CartPage",
    "CheckoutCompletePage",
    "CheckoutInformationPage",
    "CheckoutOverviewPage",
    "InventoryPage",
    "LoginPage",
    "SortOption",
]
