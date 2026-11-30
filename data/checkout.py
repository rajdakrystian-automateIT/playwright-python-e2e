"""Customer details entered during checkout."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CustomerInfo:
    first_name: str
    last_name: str
    postal_code: str


VALID_CUSTOMER = CustomerInfo("Ada", "Tester", "00-001")
CUSTOMER_WITHOUT_POSTAL_CODE = CustomerInfo("Ada", "Tester", "")
