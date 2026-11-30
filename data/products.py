"""Catalog items used by the scenarios."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Product:
    name: str
    price: Decimal


BACKPACK = Product("Sauce Labs Backpack", Decimal("29.99"))
BIKE_LIGHT = Product("Sauce Labs Bike Light", Decimal("9.99"))
