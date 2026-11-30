import pytest

from pages import InventoryPage, SortOption

pytestmark = pytest.mark.regression


def test_sort_by_price_low_to_high(inventory_page: InventoryPage) -> None:
    prices_before = inventory_page.item_prices()
    # Guard against a vacuous pass: the default order must not already be sorted.
    assert prices_before != sorted(prices_before)

    inventory_page.sort_by(SortOption.PRICE_LOW_TO_HIGH)

    prices_after = inventory_page.item_prices()
    assert prices_after == sorted(prices_before)
