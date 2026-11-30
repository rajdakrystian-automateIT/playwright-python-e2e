"""The three checkout steps: customer information, order overview, confirmation."""

from decimal import Decimal

from playwright.sync_api import expect

from data.checkout import CustomerInfo
from pages.base_page import BasePage, parse_money


class CheckoutInformationPage(BasePage):
    PATH = "/checkout-step-one.html"
    TITLE = "Checkout: Your Information"

    def submit(self, customer: CustomerInfo) -> None:
        self.page.get_by_test_id("firstName").fill(customer.first_name)
        self.page.get_by_test_id("lastName").fill(customer.last_name)
        self.page.get_by_test_id("postalCode").fill(customer.postal_code)
        self.page.get_by_test_id("continue").click()

    def expect_error(self, message: str) -> None:
        expect(self.page.get_by_test_id("error")).to_have_text(message)


class CheckoutOverviewPage(BasePage):
    PATH = "/checkout-step-two.html"
    TITLE = "Checkout: Overview"

    def item_prices(self) -> list[Decimal]:
        prices = self.page.get_by_test_id("inventory-item-price")
        expect(prices.first).to_be_visible()
        return [parse_money(text) for text in prices.all_inner_texts()]

    def subtotal(self) -> Decimal:
        return parse_money(self.page.get_by_test_id("subtotal-label").inner_text())

    def tax(self) -> Decimal:
        return parse_money(self.page.get_by_test_id("tax-label").inner_text())

    def total(self) -> Decimal:
        return parse_money(self.page.get_by_test_id("total-label").inner_text())

    def finish(self) -> None:
        self.page.get_by_test_id("finish").click()


class CheckoutCompletePage(BasePage):
    PATH = "/checkout-complete.html"
    TITLE = "Checkout: Complete!"

    def expect_order_confirmed(self, header: str) -> None:
        expect(self.page.get_by_test_id("complete-header")).to_have_text(header)
