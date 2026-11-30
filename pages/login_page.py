from playwright.sync_api import expect

from data.users import User
from pages.base_page import BasePage


class LoginPage(BasePage):
    PATH = "/"

    def login(self, user: User) -> None:
        self.page.get_by_test_id("username").fill(user.username)
        self.page.get_by_test_id("password").fill(user.password)
        self.page.get_by_test_id("login-button").click()

    def expect_loaded(self, timeout: float | None = None) -> None:
        super().expect_loaded(timeout)
        expect(self.page.get_by_test_id("login-button")).to_be_visible()

    def expect_error(self, message: str) -> None:
        expect(self.page.get_by_test_id("error")).to_have_text(message)
