from decimal import Decimal
from enum import StrEnum

from playwright.sync_api import expect

from data.products import Product
from pages.base_page import BasePage, parse_money


class SortOption(StrEnum):
    """Visible labels of the product sort dropdown."""

    NAME_A_TO_Z = "Name (A to Z)"
    NAME_Z_TO_A = "Name (Z to A)"
    PRICE_LOW_TO_HIGH = "Price (low to high)"
    PRICE_HIGH_TO_LOW = "Price (high to low)"


class InventoryPage(BasePage):
    PATH = "/inventory.html"
    TITLE = "Products"

    def add_to_cart(self, *products: Product) -> None:
        for product in products:
            self._product_card(product).get_by_role("button", name="Add to cart").click()

    def sort_by(self, option: SortOption) -> None:
        self.page.get_by_test_id("product-sort-container").select_option(label=option.value)
        # The label and the list re-render together; waiting on the label means the
        # list read afterwards is already sorted.
        expect(self.page.get_by_test_id("active-option")).to_have_text(option.value)

    def item_prices(self) -> list[Decimal]:
        prices = self.page.get_by_test_id("inventory-item-price")
        expect(prices.first).to_be_visible()
        return [parse_money(text) for text in prices.all_inner_texts()]
