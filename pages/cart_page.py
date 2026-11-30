from playwright.sync_api import expect

from data.products import Product
from pages.base_page import BasePage


class CartPage(BasePage):
    PATH = "/cart.html"
    TITLE = "Your Cart"

    def expect_items(self, *products: Product) -> None:
        """Assert the cart holds exactly these products, in this order."""
        expect(self.page.get_by_test_id("inventory-item-name")).to_have_text(
            [product.name for product in products]
        )

    def remove(self, product: Product) -> None:
        self._product_card(product).get_by_role("button", name="Remove").click()

    def checkout(self) -> None:
        self.page.get_by_test_id("checkout").click()
