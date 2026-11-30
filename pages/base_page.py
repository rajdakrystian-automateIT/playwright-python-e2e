import re
from decimal import Decimal
from typing import ClassVar

from playwright.sync_api import Locator, Page, expect

from data.products import Product

_MONEY = re.compile(r"\$(\d+(?:\.\d{2})?)")


def parse_money(text: str) -> Decimal:
    """Extract the dollar amount from texts such as ``$29.99`` or ``Tax: $3.20``."""
    match = _MONEY.search(text)
    if match is None:
        raise ValueError(f"No dollar amount found in {text!r}")
    return Decimal(match.group(1))


class BasePage:
    """Shared behaviour: navigation, URL checks and the header (cart badge, menu)."""

    PATH: ClassVar[str]
    TITLE: ClassVar[str | None] = None

    def __init__(self, page: Page) -> None:
        self.page = page

    # --- navigation -----------------------------------------------------------------

    def open(self) -> None:
        self.page.goto(self.PATH)

    def expect_loaded(self, timeout: float | None = None) -> None:
        """``timeout`` (ms) overrides the default only where slowness is the expected case."""
        expect(self.page).to_have_url(re.compile(re.escape(self.PATH) + r"$"), timeout=timeout)
        if self.TITLE is not None:
            expect(self.page.get_by_test_id("title")).to_have_text(self.TITLE, timeout=timeout)

    def _product_card(self, product: Product) -> Locator:
        """The product row (inventory, cart and overview share the same markup)."""
        name = self.page.get_by_test_id("inventory-item-name").get_by_text(product.name, exact=True)
        return self.page.get_by_test_id("inventory-item").filter(has=name)

    # --- header ---------------------------------------------------------------------

    def expect_cart_count(self, count: int) -> None:
        badge = self.page.get_by_test_id("shopping-cart-badge")
        if count == 0:
            # The app removes the badge entirely when the cart is empty.
            expect(badge).to_have_count(0)
        else:
            expect(badge).to_have_text(str(count))

    def open_cart(self) -> None:
        self.page.get_by_test_id("shopping-cart-link").click()

    def logout(self) -> None:
        # The burger button carries no data-test attribute: fall back to its role.
        self.page.get_by_role("button", name="Open Menu").click()
        self.page.get_by_test_id("logout-sidebar-link").click()
