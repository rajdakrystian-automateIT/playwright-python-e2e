"""Public demo accounts.

These credentials are published on the login page of the demo application and are
intended for automation practice. They are not secrets.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class User:
    username: str
    password: str


DEMO_PASSWORD = "secret_sauce"

STANDARD_USER = User("standard_user", DEMO_PASSWORD)
LOCKED_OUT_USER = User("locked_out_user", DEMO_PASSWORD)
# Responds slowly on purpose: login takes about 5 s (measured), the default expect timeout.
PERFORMANCE_GLITCH_USER = User("performance_glitch_user", DEMO_PASSWORD)
# Ships with deliberate UI bugs, e.g. product sorting does nothing.
PROBLEM_USER = User("problem_user", DEMO_PASSWORD)
STANDARD_USER_WRONG_PASSWORD = User("standard_user", "not_the_right_password")
