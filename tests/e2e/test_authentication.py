import pytest
from playwright.sync_api import Page

from data import messages
from data.users import LOCKED_OUT_USER, STANDARD_USER, STANDARD_USER_WRONG_PASSWORD
from pages import InventoryPage, LoginPage

pytestmark = pytest.mark.regression


@pytest.fixture
def login_page(page: Page) -> LoginPage:
    login = LoginPage(page)
    login.open()
    login.expect_loaded()
    return login


@pytest.mark.smoke
def test_standard_user_can_log_in(login_page: LoginPage) -> None:
    login_page.login(STANDARD_USER)

    InventoryPage(login_page.page).expect_loaded()


def test_locked_out_user_sees_locked_out_error(login_page: LoginPage) -> None:
    login_page.login(LOCKED_OUT_USER)

    login_page.expect_error(messages.LOCKED_OUT_ERROR)
    login_page.expect_loaded()


def test_wrong_password_shows_credentials_error(login_page: LoginPage) -> None:
    login_page.login(STANDARD_USER_WRONG_PASSWORD)

    login_page.expect_error(messages.WRONG_CREDENTIALS_ERROR)
    login_page.expect_loaded()


def test_logout_returns_to_login_and_blocks_inventory(inventory_page: InventoryPage) -> None:
    inventory_page.logout()

    login_page = LoginPage(inventory_page.page)
    login_page.expect_loaded()

    inventory_page.open()
    login_page.expect_loaded()
    login_page.expect_error(messages.INVENTORY_REQUIRES_LOGIN_ERROR)
